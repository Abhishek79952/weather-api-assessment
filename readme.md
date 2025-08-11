# Weather API using Django Framework
This project is a Django-based Weather API that lets you get weather details and summary statistics. One can easily explore and test the API with the help of Swagger.

# Endpoints
### 1. GET `/api/weather/`
Fetches raw weather data from the database.  
- Supports filtering by `date` and `station_id`  
- Paginated results for large datasets  

### 2. GET `/api/weather/stats/`
Returns pre-calculated yearly statistics for each weather station, including:  
- Average maximum temperature (°C)  
- Average minimum temperature (°C)  
- Total precipitation (cm)  
- Supports filtering by `date` and `station_id`  

### 3. GET `/swagger`
Opens the interactive API documentation (Swagger UI) to explore and test all available endpoints.

# Project Setup and Installation
1. Clone the project
2. Install the docker using this  [link](https://docs.docker.com/engine/install/).
3. Run the docker container using below command:-
```bash
docker-compose up --build
```

### **Run Phase (`start.sh`)**
When the container starts, it executes the `start.sh` script:


1. Creates migration files for the weather_api app. Applies migrations to set up the database schema.

2. Runs a custom Django management command to load initial weather data.

3. Starts the Django development server, listening on all interfaces at port 8000.


Once the server is running, open your browser and visit:  
[http://localhost:8000](http://localhost:8000)


## API Endpoints Responses

### 1. GET `/api/weather/`

<img src="screenshots/weather-api-get-response.png" alt="" />

### 2. GET `/api/weather/stats/`

<img src="screenshots/stats-api-get-response.png" alt="" />

### 3. GET `/swagger`

<img src="screenshots/swagger_api_img.png" alt="" />

# Insertion count check
## For Weather Data
<img src="screenshots/weather-data-insertion.png" alt="" />

## For Statistcial Data
<img src="screenshots/terminal-insertion-stats-logs.png" alt="" />

# Testing
To run the testcases use this command:-
```bash
python manage.py test
```
<img src="screenshots/test_img.png" alt="coverage output" />

# Coverage
To get the coverage use this command:-
```bash
coverage run --source='.' manage.py test
coverage report
```
<img src="screenshots/coverage_img.png" alt="coverage output" />

### AWS Deployment, 
We can follow steps in the [approach.md](./approach.md) file for the deployment part.
