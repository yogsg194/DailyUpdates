from django.shortcuts import render, redirect
from django.contrib.auth.hashers import make_password, check_password
from django.contrib import messages
from .models import User
import requests
from datetime import datetime

# Home page view
import requests
from django.shortcuts import render
from django.core.cache import cache

def is_valid_image(url):
    """Check if the image URL is valid and accessible."""
    if not url.startswith(("http://", "https://")):  # Ensure it's a proper URL
        return False

    try:
        with requests.Session() as session:
            response = session.head(url, timeout=3)  # Use HEAD request for efficiency
            return response.status_code == 200 and "image" in response.headers.get("Content-Type", "")
    except requests.RequestException:
        return False  # Return False if request fails

def home(request):
    """Fetch latest news, filter out articles without valid images, and return only 6 articles."""
    
    # Check if news is cached (Avoids frequent API calls)
    cached_news = cache.get("latest_news")
    if cached_news:
        return render(request, "home.html", {"news_data": cached_news})

    API_KEY = "62b915cb9bd540d28a6d93fa078bb66f"
    url = f"https://newsapi.org/v2/top-headlines?country=us&sortBy=publishedAt&pageSize=6&apiKey={API_KEY}"
    
    try:
        response = requests.get(url, timeout=5)  # Set timeout to avoid hanging
        response.raise_for_status()  # Raise error if request fails
        articles = response.json().get("articles", [])  # Extract articles
    except requests.RequestException:
        articles = []  # If request fails, return an empty list

    # Filter news articles that have a valid image
    filtered_news = [article for article in articles if article.get("urlToImage") and is_valid_image(article["urlToImage"])]

    # Cache the filtered news for 1 hour (3600 seconds)
    cache.set("latest_news", filtered_news, timeout=3600)

    return render(request, "home.html", {"news_data": filtered_news})




def stories(request):
    return render(request,"stories.html")
def blog(request):
    return render(request,"blog.html")
    
# Login view
def login(request):
    if request.method == "POST":
        email = request.POST.get('email')
        password = request.POST.get('password')

        try:
            user = User.objects.get(email=email)
            # Using check_password to validate the password
            if user.check_password(password):
                # If user authentication is successful, store session data
                request.session['user_name'] = user.name
                request.session['user_email'] = user.email
                return redirect('home')  # Redirect to home after successful login
            else:
                # If password doesn't match, show error
                messages.error(request, "Invalid password.")
                return render(request, 'login.html')

        except User.DoesNotExist:
            # If the user doesn't exist, show error
            messages.error(request, "User with this email doesn't exist.")
            return render(request, 'login.html')

    return render(request, "login.html")

# Signup view
def signup(request):
    if request.method == "POST":
        name = request.POST.get('name')
        email = request.POST.get('email')
        password = request.POST.get('password')

        # Validate the data as necessary
        if name and email and password:
            # Check if email already exists in the database
            if User.objects.filter(email=email).exists():
                # If email already exists, show an error message
                messages.error(request, "Email is already registered.")
                return render(request, 'signup.html')

            # Hash the password using make_password from django.contrib.auth.hashers
            hashed_password = make_password(password)

            # Create a new User instance and save to the database
            user = User(name=name, email=email, password=hashed_password)
            user.save()

            messages.success(request, "Account created successfully!")
            return redirect('login')  # Redirect to login page after successful sign-up
        else:
            # Handle invalid form data
            messages.error(request, "All fields are required.")
            return render(request, 'signup.html')

    return render(request, "signup.html")

# Stories page view
API_KEY = "62b915cb9bd540d28a6d93fa078bb66f"  # Replace with your actual NewsAPI key
NEWS_API_URL = "https://newsapi.org/v2/top-headlines"
categories = {
        "entertainment": "https://www.avenga.com/wp-content/uploads/2024/10/Trends-in-the-Media-and-Entertainment-Industry.png",
        "science": "https://img.freepik.com/free-vector/hand-drawn-science-education-background_23-2148499325.jpg",
        "technology": "https://i.ytimg.com/vi/9ZdNopKi7M0/maxresdefault.jpg",
        "sports": "https://t3.ftcdn.net/jpg/02/78/42/76/360_F_278427683_zeS9ihPAO61QhHqdU1fOaPk2UClfgPcW.jpg",
        "travel": "https://thetourwala.com/wp-content/uploads/2024/12/F.jpg",
        "fashion": "https://trendyartideas.com/wp-content/uploads/2025/01/What-Is-Fashion-Illustration.jpg",
    }

def get_news(category):
    """Fetch news from NewsAPI based on category."""
    params = {
        "apiKey": API_KEY,
        "category": category,
        "country": "us",
        "pageSize": 6,
    }
    response = requests.get(NEWS_API_URL, params=params)
    if response.status_code == 200:
        return response.json().get("articles", [])
    return []

def stories(request):
    """Show all categories as cards."""
    news_data = {category: [] for category in categories}  # Only pass categories, no articles
    return render(request, "stories.html", {"categories": categories})

def category_news(request, category):
    """Show news articles for a specific category."""
    if category not in categories:
        return render(request, "404.html")  # Handle invalid categories
    articles = get_news(category)
    return render(request, "Categories.html", {"category": category, "articles": articles})


# Logout view
def logout(request):
    try:
        del request.session['user_name']
        del request.session['user_email']
    except KeyError:
        pass
    return redirect('home')  # Redirect to home after logout


def weather(request):
    weather_data = None
    error_message = None
    location = request.GET.get('location') or 'Mumbai'

    if location:
        api_key = ' 4d50fe32eecb4d3e870160506250902'  # Replace with your actual key
        forecast_url = f"http://api.weatherapi.com/v1/forecast.json?key={api_key}&q={location}&days=8&aqi=no&alerts=no"

        try:
            response = requests.get(forecast_url)
            data = response.json()

            if response.status_code == 200 and 'forecast' in data:
                # Skip today and only take the next 7 days
                forecast_days = data['forecast']['forecastday'][1:8]

                weather_data = {
                    'location': data['location']['name'],
                    'forecast': [
                        {
                            'date': datetime.strptime(day['date'], "%Y-%m-%d").strftime("%A, %d %b"),  # Format date
                            'temperature': day['day']['avgtemp_c'],
                            'condition': day['day']['condition']['text'],
                            'icon': day['day']['condition']['icon'],
                            'humidity': day['day']['avghumidity'],
                            'wind_speed': day['day']['maxwind_kph']
                        }
                        for day in forecast_days
                    ]
                }
            else:
                error_message = data.get("error", {}).get("message", "City not found.")

        except requests.exceptions.RequestException as e:
            error_message = f"Error fetching weather data: {e}"

    return render(request, "weather.html", {'weather_data': weather_data, 'error_message': error_message})

