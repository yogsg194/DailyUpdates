from django.db import models
from django.contrib.auth.hashers import check_password

class User(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)  # Store hashed passwords instead of plain text

    def __str__(self):
        return self.name

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    class Meta:
        db_table = 'User'  # Set custom table name here
