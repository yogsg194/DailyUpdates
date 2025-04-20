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
        db_table = 'Users'  # Set custom table name here
    
class BlogPost(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField()
    image = models.ImageField(upload_to='blog_images/')
    created_at = models.DateTimeField(auto_now_add=True)

class Comment(models.Model):
    blog = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='comments')
    name = models.CharField(max_length=100)
    email = models.EmailField()
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Comment by {self.name} on {self.blog.title}'

class LiveStream(models.Model):
    title = models.CharField(max_length=255)
    embed_code = models.TextField(help_text="Paste the full YouTube embed code here.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title    

 