import os
import logging
from datetime import datetime
from django.db.models import Q
from django.db import transaction
from django.db.models import Avg, Sum
from .models import WeatherRecord, Statistic
from django.db.models.functions import ExtractYear
from django.conf import settings

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)


BATCH_SIZE = getattr(settings, 'WEATHER_BATCH_SIZE', 1000)
STATISTICS_BATCH_SIZE = getattr(settings, 'STATISTICS_BATCH_SIZE', 500)


def read_data():
    logger.info("Reading txt files to dump data")
    folder = "data/wx_data"
    weather_data = []
    processed_files = 0
    skipped_rows = 0

    try:
        if not os.path.exists(folder):
            logger.error(f"Data folder '{folder}' does not exist")
            return []

        for file in os.scandir(folder):
            if file.name.endswith(".txt"):
                station = file.name.split(".")[0]
                logger.debug(
                    f"Processing file: {file.name} for station: {station}")

                try:
                    with open(file.path, "r") as input_file:
                        for line_number, row in enumerate(input_file, 1):
                            data = row.strip().split("\t")

                            if len(data) < 4:
                                logger.warning(
                                    f"Insufficient data in {file.name}:{line_number} - {row.strip()}")
                                skipped_rows += 1
                                continue

                            try:
                                date = (
                                    datetime.strptime(data[0], "%Y%m%d").date()
                                    if data[0] != "-9999"
                                    else None
                                )
                                maximum_temperature = (
                                    int(data[1]) if data[1] != "-9999" else None
                                )
                                minimum_temperature = (
                                    int(data[2]) if data[2] != "-9999" else None
                                )
                                precipitation = (
                                    int(data[3]) if data[3] != "-9999" else None
                                )
                            except (ValueError, IndexError) as e:
                                logger.warning(
                                    f"Invalid data in {file.name}:{line_number} - {row.strip()} - Error: {e}")
                                skipped_rows += 1
                                continue

                            weather_data.append(
                                WeatherRecord(
                                    station=station,
                                    date=date,
                                    maximum_temperature=maximum_temperature,
                                    minimum_temperature=minimum_temperature,
                                    precipitation=precipitation,
                                )
                            )

                    processed_files += 1
                    logger.debug(f"Successfully processed file: {file.name}")

                except IOError as e:
                    logger.error(f"Error reading file {file.name}: {e}")
                    continue
                except Exception as e:
                    logger.error(
                        f"Unexpected error processing file {file.name}: {e}")
                    continue

        logger.info(
            f"File reading completed. Processed {processed_files} files, found {len(weather_data)} valid rows, skipped {skipped_rows} invalid rows")
        return weather_data

    except Exception as e:
        logger.error(f"Critical error during data reading: {str(e)}")
        return []


def dump_wx_data():
    start = datetime.now()
    weather_data = []
    total_inserted = 0
    failed_batches = 0

    try:
        logger.info("Starting weather data ingestion process")
        weather_data = read_data()

        if not weather_data:
            logger.warning("No weather data to insert")
            return

        total_records = len(weather_data)
        logger.info(
            f"Starting bulk insertion of {total_records} records in batches of {BATCH_SIZE}")

        for i in range(0, total_records, BATCH_SIZE):
            batch = weather_data[i:i + BATCH_SIZE]
            batch_number = (i // BATCH_SIZE) + 1
            total_batches = (total_records + BATCH_SIZE - 1) // BATCH_SIZE

            try:
                with transaction.atomic():
                    created_objects = WeatherRecord.objects.bulk_create(
                        batch,
                        ignore_conflicts=True,
                        batch_size=BATCH_SIZE
                    )
                    batch_inserted = len(batch)
                    total_inserted += batch_inserted

                    logger.info(
                        f"Batch {batch_number}/{total_batches}: Successfully inserted {batch_inserted} records")

            except Exception as batch_error:
                failed_batches += 1
                logger.error(
                    f"Batch {batch_number}/{total_batches}: Failed to insert batch - {batch_error}")

                individual_success = 0
                for record in batch:
                    try:
                        record.save()
                        individual_success += 1
                        total_inserted += 1
                    except Exception as record_error:
                        logger.warning(
                            f"Failed to insert individual record: {record_error}")

                if individual_success > 0:
                    logger.info(
                        f"Batch {batch_number}: Recovered {individual_success} records through individual insertion")

        success_rate = (total_inserted / total_records *
                        100) if total_records > 0 else 0
        logger.info(
            f"Weather data insertion completed. Success rate: {success_rate:.2f}% ({total_inserted}/{total_records})")

        if failed_batches > 0:
            logger.warning(f"Total failed batches: {failed_batches}")

    except Exception as e:
        logger.error(f"Critical error during weather data insertion: {e}")

    finally:
        end = datetime.now()
        duration = (end - start).total_seconds()
        logger.info(
            f"Weather data insertion process completed in {duration:.2f} seconds. Total inserted: {total_inserted}")


def dump_statistics():

    start = datetime.now()
    total_inserted = 0
    failed_batches = 0

    try:
        logger.info("Starting statistics calculation and insertion process")

        total_weather_records = WeatherRecord.objects.count()
        logger.info(
            f"Processing statistics for {total_weather_records} weather records")

        if total_weather_records == 0:
            logger.warning(
                "No weather records found for statistics calculation")
            return

        statistics_query = (
            WeatherRecord.objects.exclude(
                Q(maximum_temperature__isnull=True) |
                Q(minimum_temperature__isnull=True) |
                Q(precipitation__isnull=True) |
                Q(date__isnull=True)
            )
            .annotate(year=ExtractYear("date"))
            .values("station", "year")
            .annotate(
                average_max_temperature=Avg("maximum_temperature"),
                average_min_temperature=Avg("minimum_temperature"),
                total_precipitation=Sum("precipitation"),
            )
            .order_by("station", "year")
        )

        total_stats = statistics_query.count()
        logger.info(
            f"Found {total_stats} station-year combinations for statistics")

        if total_stats == 0:
            logger.warning("No valid statistics to calculate")
            return

        processed_count = 0

        for i in range(0, total_stats, STATISTICS_BATCH_SIZE):
            batch_stats = list(statistics_query[i:i + STATISTICS_BATCH_SIZE])
            batch_number = (i // STATISTICS_BATCH_SIZE) + 1
            total_batches = (
                total_stats + STATISTICS_BATCH_SIZE - 1) // STATISTICS_BATCH_SIZE

            try:
                statistics_objects = []

                for stat in batch_stats:

                    if (stat["average_max_temperature"] is not None and
                        stat["average_min_temperature"] is not None and
                            stat["total_precipitation"] is not None):

                        statistics_objects.append(
                            Statistic(
                                station=stat["station"],
                                year=stat["year"],
                                average_max_temperature=round(
                                    stat["average_max_temperature"], 2),
                                average_min_temperature=round(
                                    stat["average_min_temperature"], 2),
                                total_precipitation=stat["total_precipitation"],
                            )
                        )

                if statistics_objects:
                    with transaction.atomic():
                        Statistic.objects.bulk_create(
                            statistics_objects,
                            ignore_conflicts=True,
                            batch_size=STATISTICS_BATCH_SIZE
                        )

                        batch_inserted = len(statistics_objects)
                        total_inserted += batch_inserted
                        processed_count += len(batch_stats)

                        logger.info(
                            f"Statistics batch {batch_number}/{total_batches}: Successfully processed {batch_inserted} statistics")
                else:
                    logger.warning(
                        f"Statistics batch {batch_number}/{total_batches}: No valid statistics to insert")
                    processed_count += len(batch_stats)

            except Exception as batch_error:
                failed_batches += 1
                logger.error(
                    f"Statistics batch {batch_number}/{total_batches}: Failed to insert batch - {batch_error}")
                processed_count += len(batch_stats)

        success_rate = (total_inserted / total_stats *
                        100) if total_stats > 0 else 0
        logger.info(
            f"Statistics insertion completed. Success rate: {success_rate:.2f}% ({total_inserted}/{total_stats})")

        if failed_batches > 0:
            logger.warning(
                f"Total failed statistics batches: {failed_batches}")

    except Exception as e:
        logger.error(f"Critical error during statistics calculation: {e}")

    finally:
        end = datetime.now()
        duration = (end - start).total_seconds()
        logger.info(
            f"Statistics calculation and insertion completed in {duration:.2f} seconds. Total inserted: {total_inserted}")


def process_weather_data_pipeline():
    pipeline_start = datetime.now()
    logger.info("=" * 60)
    logger.info("Starting complete weather data processing pipeline")
    logger.info("=" * 60)

    try:

        logger.info("Step 1: Processing weather data files")
        dump_wx_data()

        logger.info("Step 2: Calculating and storing statistics")
        dump_statistics()

        logger.info("Weather data processing pipeline completed successfully")

    except Exception as e:
        logger.error(f"Pipeline failed with critical error: {e}")

    finally:
        pipeline_end = datetime.now()
        total_duration = (pipeline_end - pipeline_start).total_seconds()
        logger.info("=" * 60)
        logger.info(
            f"Pipeline execution completed in {total_duration:.2f} seconds")
        logger.info("=" * 60)
