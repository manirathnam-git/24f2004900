from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Student(db.Model):
    student_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    branch = db.Column(db.String(50), nullable=False)
    cgpa = db.Column(db.Float, nullable=False)
    approved = db.Column(db.Boolean, default=False)
    # Relationship to track student applications
    resume = db.Column(db.String(200), nullable=True)
    applications = db.relationship('Application', backref='student', cascade="all, delete-orphan")

class Company(db.Model):
    company_id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    approved = db.Column(db.Boolean, default=False)
    # Relationship to track jobs posted by company
    hr_contact = db.Column(db.String(20))
    website = db.Column(db.String(100))
    jobs = db.relationship('Job', backref='company', cascade="all, delete-orphan")

class Job(db.Model):
    job_id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    package = db.Column(db.String(50), nullable=False)
    min_cgpa = db.Column(db.Float, nullable=False)
    approved = db.Column(db.Boolean, default=False)
    company_id = db.Column(db.Integer, db.ForeignKey('company.company_id'), nullable=False)
    deadline = db.Column(db.String(50)) 
    status = db.Column(db.String(20), default='Open')
    eligible_branches = db.Column(db.String(200), default="All") 
    applications = db.relationship('Application', backref='job', cascade="all, delete-orphan")

class Application(db.Model):
    app_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.student_id'), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('job.job_id'), nullable=False)
    # Status can be 'Pending', 'Accepted', or 'Rejected'
    applied_at = db.Column(db.DateTime, default=db.func.now())
    status = db.Column(db.String(20), default='Pending')
