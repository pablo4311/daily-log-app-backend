import requests
import os
import math
from django.shortcuts import render
from rest_framework.decorators import api_view
from .models import Employee
from django.http import JsonResponse
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import ItemsSerializer

from datetime import datetime, timedelta

# Create your views here.

# views.py

def home(request):
    return HttpResponse("Hello, World!")



class ItemsView(APIView):
    def post(self, request):
        # Deserialize the incoming JSON request
        serializer = ItemsSerializer(data=request.data)

        if serializer.is_valid():
            # get points and lifeCycleUsed for calculation

            direction_api_url   = "https://api.mapbox.com/directions/v5/mapbox/driving"
            access_token        = os.getenv('ACCESS_TOKEN');
            currrentLocation          = serializer.validated_data['currentLocation']
            pickupLocation         = serializer.validated_data['pickupLocation']
            dropoffLocation        = serializer.validated_data['dropoffLocation']
            lifeCycleUsed       = serializer.validated_data['lifeCycleUsed']

            # get first part (startPoint to pickupLocation)

          
            response = requests.get(
                f"{direction_api_url}/{currrentLocation['x']},{currrentLocation['y']};{pickupLocation['x']},{pickupLocation['y']};{dropoffLocation['x']},{dropoffLocation['y']}?geometries=geojson&access_token={access_token}"
            )


            data = response.json()

            # geometry
            geometry =   data['routes'][0]['geometry']

            pickup_total_distance = data['routes'][0]['legs'][0]['distance']
            pickup_total_duration = data['routes'][0]['legs'][0]['duration']

            dropoff_total_distance = data['routes'][0]['legs'][1]['distance']
            dropoff_total_duration = data['routes'][0]['legs'][1]['duration']

            total_duration = data['routes'][0]['duration'] 
            total_distance = data['routes'][0]['distance'] 


            

            # Convert total duration 
            total_duration_hours = round(total_duration / 3600, 1)   # Convert seconds to hours
            pickup_duration_hours = round(pickup_total_duration / 3600 , 1) 
            dropoff_duration_hours = round(dropoff_total_duration / 3600 , 1) 


            total_distance_miles = round(total_distance / 1609.34, 1)
            pickup_distance_miles = round(pickup_total_distance / 1609.34, 1)
            dropoff_distance_miles = round(dropoff_total_distance / 1609.34, 1)

            # average speed 
            total_speed = total_distance_miles / total_duration_hours
            pickup_speed = round(pickup_distance_miles / pickup_duration_hours, 1)
            dropoff_speed = round(dropoff_distance_miles / dropoff_duration_hours, 1)

            # Constants for trip rules
            DAILY_DRIVING_LIMIT = 11  # 11 hours max driving per day
            REST_BREAK_TIME = 0.5  # 30 minutes rest break after 8 hours of driving
            LIFECYCLE_LIMIT = 70  # 70 hours max over 8 days
            FUELING_LENGTH = 1000
            FUELING_TIME_PER_MILES = 0.5  # 30 minutes per 1000 miles
            PICKUP_DROPOFF_TIME = 1  # 1 hour for picking up or dropping off

            # Current lifeCycleUsed (hours), which tracks accumulated driving time from the past 7 days
            

            # Calculate the total fueling time based on the trip distance
            total_distance_miles = math.ceil(total_distance / 1609.34)   # Convert meters to miles
            fueling_time = math.floor(total_distance_miles / 1000)  # Total fueling time in minutes

            # Calculate the number of days required to complete the trip

            # days_required = total_duration_hours // DAILY_DRIVING_LIMIT
            days_required = math.ceil(total_duration_hours / DAILY_DRIVING_LIMIT)

            print(f"Total trip duration is {total_duration_hours} hours, which will require {days_required} days.")



            # Initialize logs array for frontend
            logs = []

            counter = 0  
            counter_for_fuel = 0   # counting fuel
            counter_for_limit = 0
            continue_drive_time = 0
            current_speed = pickup_speed
            actual_time = 0
            unit = 0.1
            day_count = 0
            actual_driving_time = 0
            
            while round(counter, 1) <= total_duration_hours:
                if round(lifeCycleUsed + actual_driving_time) == LIFECYCLE_LIMIT:

                    logs.append({
                        'event': "Driving",
                        'duration': round(continue_drive_time ,1),
                        'role': "Driving",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })
                    actual_time += round(continue_drive_time ,1)
                    logs.append({
                        'event': "LIFECYCLE_LIMIT",
                        'duration': 10,
                        'role': "DutyOff",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })
                    
                    actual_driving_time = 0
                    actual_time += 10
                    lifeCycleUsed = 0
                    continue_drive_time = 0
                elif round(counter, 1) == pickup_duration_hours:

                    logs.append({
                        'event': "Driving",
                        'duration': round(continue_drive_time ,1),
                        'role': "Driving",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })
                    actual_time += round(continue_drive_time ,1)
                    logs.append({
                        'event': "Picking Up",
                        'duration': PICKUP_DROPOFF_TIME,
                        'role': 'DutyOn',
                        'actual_time': actual_time,
                        'day_count': day_count
                    })
                    actual_time += PICKUP_DROPOFF_TIME
                    continue_drive_time = 0
                    current_speed = dropoff_speed
                elif round(counter, 1) == total_duration_hours:

                    logs.append({
                        'event': "Driving",
                        'duration': round(continue_drive_time ,1),
                        'role': "Driving",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })

                    actual_time += round(continue_drive_time ,1)

                    logs.append({
                        'event': "Droping Off",
                        'duration': PICKUP_DROPOFF_TIME,
                        'role': 'DutyOn',
                        'actual_time': actual_time,
                        'day_count': day_count
                    })
                    actual_time += PICKUP_DROPOFF_TIME
                    continue_drive_time = 0
                elif round(current_speed * counter_for_fuel) > FUELING_LENGTH:

                    logs.append({
                        'event': "Driving",
                        'duration': round(continue_drive_time - unit ,1),
                        'role': "Driving",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })

                    actual_time += round(continue_drive_time - unit ,1)

                    logs.append({
                        'event': "Fueling",
                        'duration': FUELING_TIME_PER_MILES,
                        'role': 'DutyOn',
                        'actual_time': actual_time,
                        'day_count': day_count
                    })

                    actual_time += FUELING_TIME_PER_MILES
                    counter_for_fuel = 0
                    continue_drive_time = 0

                elif math.floor(continue_drive_time) == 8:

                    logs.append({
                        'event': "Driving",
                        'duration': round(continue_drive_time - unit , 1),
                        'role': "Driving",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })

                    actual_time += round(continue_drive_time - unit , 1)

                    logs.append({
                        'event': "Resting 0.5-hour",
                        'duration': REST_BREAK_TIME,
                        'role': 'DutyOff',
                        'actual_time': actual_time,
                        'day_count': day_count
                    })
                    actual_time += REST_BREAK_TIME
                    continue_drive_time = 0

                elif round(actual_time) < 24 and counter_for_limit > 11:

                    logs.append({
                        'event': "Driving",
                        'duration': round(continue_drive_time ,1),
                        'role': "Driving",
                        'actual_time': actual_time,
                        'day_count': day_count
                    })

                    actual_time += round(continue_drive_time ,1)
                    
                    logs.append({
                        'event': "Sleeper Birth",
                        'duration': math.ceil((24 - round(actual_time, 1)) * 2)/2,
                        'role': 'Sleeper Birth',
                        'actual_time': actual_time,
                        'day_count': day_count
                    })

                    day_count += 1
                    counter_for_limit = 0
                    # counter_for_fuel = 0
                    actual_time = 0
                    continue_drive_time = 0
                
                counter_for_limit += unit
                continue_drive_time += unit
                counter_for_fuel += unit
                actual_driving_time += unit
                counter += unit

            #  Customize event logs (for pick-up, drop-off, driving, rest breaks, and fueling)
            max_day_count = max(log['day_count'] for log in logs)
            logs_by_daily = [[] for _ in range(max_day_count + 1)] 
            
            for log in logs:
                logs_by_daily[log['day_count']].append(log)
                 
            # Get current date and time
            current_date = datetime.now()

            # Extract year, month, and day
            year = current_date.year
            month = current_date.month
            day = current_date.day

            return Response({
                'year': year,
                'month': month,
                'day': day,
                'logs_by_daily' : logs_by_daily,
                'geometry' : geometry,
                'pickup_duration_hours': pickup_duration_hours,
                'total_duration_hours': total_duration_hours,
                'total_distance_miles': total_distance_miles,
                'pickup_speed' :  pickup_speed,
                'dropoff_speed' : dropoff_speed,
                'actual_time' : round(actual_time, 1),
                'day_count': day_count
            }, status=status.HTTP_201_CREATED)
        
        # If serializer validation fails
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
