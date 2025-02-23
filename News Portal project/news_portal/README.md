# News Portal Project

## Description
This is a News Portal project built using Django. It features user authentication, including Google Login via Django-Allauth, and allows users to read, post, and manage news articles.

## Project Preview
_Add a screenshot of your project here_

---

## Installation and Setup
### Clone the Repository
```bash
git clone https://github.com/your-username/news-portal.git
cd DailyUpdates/News Portal project/news-portal
```

### Create a Virtual Environment (Optional but Recommended)
```bash
python -m venv venv
source venv/bin/activate  # On macOS/Linux
venv\Scripts\activate  # On Windows
```

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Configure Environment Variables
Create a `.env` file and add necessary configurations such as:
```env
SECRET_KEY=your_secret_key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
GOOGLE_CLIENT_ID=your_client_id
GOOGLE_CLIENT_SECRET=your_client_secret
```

### Apply Migrations
```bash
python manage.py migrate
```

### Create a Superuser (For Admin Access)
```bash
python manage.py createsuperuser
```

### Run the Development Server
```bash
python manage.py runserver
```
Access the project at `http://127.0.0.1:8000/`

---

## Git Commands for Version Control

### Basic Git Workflow
```bash
git status   # Check status
git add .    # Stage all changes
git commit -m "Your commit message"  # Commit changes
git push origin main  # Push to the main branch
```

### Working with Branches
```bash
git branch feature-branch  # Create a new branch
git checkout feature-branch  # Switch to the new branch
git push origin feature-branch  # Push branch to remote repository
```

### Merging Branches
```bash
git checkout main  # Switch to the main branch
git merge feature-branch  # Merge changes from feature-branch
git push origin main  # Push updated main branch to remote
```

### Deleting a Branch
```bash
git branch -d feature-branch  # Delete local branch
git push origin --delete feature-branch  # Delete remote branch
```

### Stashing Changes (If You Need to Switch Branches Temporarily)
```bash
git stash  # Stash current changes
git checkout another-branch  # Switch to another branch
git stash pop  # Apply stashed changes back
```

---

## Contributors
- Your Name - [GitHub Profile](https://github.com/your-username)

## License
This project is licensed under the MIT License.

---

Now you can push this to your repository with:
```bash
git add README.md
git commit -m "Added README file"
git push origin main
```

Let me know if you need any modifications! 🚀

