import os
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, session, url_for
from models import db, Student, Company, Job, Application
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///placement.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Configuration
UPLOAD_FOLDER = 'static/resumes'
ALLOWED_EXTENSIONS = {'pdf'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure the folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

db.init_app(app)

@app.before_request
def create_tables():
    db.create_all()

# ---------------- Home ----------------
@app.route('/')
def home():
    return render_template('index.html')

# ---------------- Student Register ----------------
@app.route('/student_register', methods=['GET', 'POST'])
def student_register():
    if request.method == 'POST':
        hashed = generate_password_hash(request.form['password'])
        student = Student(
            name=request.form['name'],
            email=request.form['email'],
            password=hashed,
            branch=request.form['branch'],
            cgpa=request.form['cgpa']
        )
        db.session.add(student)
        db.session.commit()
        return redirect('/login')
    return render_template('student_register.html')

# ---------------- Company Register ----------------
@app.route('/company_register', methods=['GET', 'POST'])
def company_register():
    if request.method == 'POST':
        hashed = generate_password_hash(request.form['password'])
        company = Company(
            company_name=request.form['company_name'],
            email=request.form['email'],
            password=hashed
        )
        db.session.add(company)
        db.session.commit()
        return redirect('/login')
    return render_template('company_register.html')

# ---------------- Login ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        student = Student.query.filter_by(email=email).first()
        if student and check_password_hash(student.password, password):
            if not student.approved:
                return render_template('login.html', error="Your account is pending admin approval.")
            session['role'] = 'student'
            session['user_id'] = student.student_id
            return redirect('/student_dashboard')

        company = Company.query.filter_by(email=email).first()
        if company and check_password_hash(company.password, password):
            if not company.approved:
                return render_template('login.html', error="Your account is pending admin approval.")
            session['role'] = 'company'
            session['user_id'] = company.company_id
            return redirect('/company_dashboard')

        if email == "admin@portal.com" and password == "admin":
            session['role'] = 'admin'
            return redirect('/admin_dashboard')

        return render_template('login.html', error="Invalid email or password.")
    return render_template('login.html')

# ---------------- Student Dashboard ----------------
@app.route('/student_dashboard')
def student_dashboard():
    if session.get('role') != 'student': 
        return redirect('/login')
        
    student = db.session.get(Student, session['user_id'])
    
    potential_jobs = Job.query.join(Company).filter(
        Company.approved == True, 
        Job.approved == True, 
        Job.min_cgpa <= student.cgpa
    ).all()
    
    eligible_jobs = []
    for job in potential_jobs:
        branch_list = [b.strip().upper() for b in job.eligible_branches.split(',')]
        if "ALL" in branch_list or student.branch.strip().upper() in branch_list:
            eligible_jobs.append(job)
    
    applications = Application.query.join(Job).filter(
        Application.student_id == student.student_id,
        Job.approved == True
    ).all()
    
    return render_template('student_dashboard.html', 
                           jobs=eligible_jobs, 
                           applications=applications, 
                           student=student)

# ---------------- Company Dashboard ----------------
@app.route('/company_dashboard', methods=['GET', 'POST'])
def company_dashboard():
    if session.get('role') != 'company':
        return redirect('/login')

    comp_id = session.get('user_id')
    company = db.session.get(Company, comp_id)

    if request.method == 'POST':
        # logic to post a new job drive
        new_job = Job(
            title=request.form['title'],
            package=request.form['package'],
            min_cgpa=float(request.form['min_cgpa']),
            deadline=request.form['deadline'],
            eligible_branches=request.form['eligible_branches'],
            description=request.form['description'],
            company_id=comp_id,
            approved=False  # Drives start as pending admin approval
        )
        db.session.add(new_job)
        db.session.commit()
        return redirect(url_for('company_dashboard'))

    # Fetch data for the dashboard
    jobs = Job.query.filter_by(company_id=comp_id).all()
    
    # Fetch all applications for jobs belonging to this specific company
    applications = Application.query.join(Job).filter(Job.company_id == comp_id).all()
    
    # Calculate stats for the professional boxes
    total_drives = Job.query.filter_by(company_id=comp_id, approved=True).count()
    total_apps = len(applications)

    return render_template('company_dashboard.html', 
                           company=company, 
                           jobs=jobs, 
                           applications=applications,
                           total_drives=total_drives, 
                           total_apps=total_apps)

# ---------------- Admin Dashboard ----------------
@app.route('/admin_dashboard')
def admin_dashboard():
    if session.get('role') != 'admin': 
        return redirect('/login')
    

    placement_history = Application.query.filter_by(status='Selected').all()
    
    return render_template('admin_dashboard.html', 
                           students=Student.query.all(), 
                           companies=Company.query.all(), 
                           jobs=Job.query.all(),
                           applications=Application.query.all(), 
                           placement_history=placement_history, 
                           stats=get_approved_stats())

@app.route('/approve_student/<int:id>')
def approve_student(id):
    student = db.session.get(Student, id)
    if student:
        student.approved = True
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/approve_company/<int:id>')
def approve_company(id):
    company = db.session.get(Company, id)
    if company:
        company.approved = True
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/approve_job/<int:id>')
def approve_job(id):
    job = db.session.get(Job, id)
    if job:
        job.approved = True
        db.session.commit()
    return redirect('/admin_dashboard')

#----------------------------------Resume---------------------------------------------------
@app.route('/upload_resume', methods=['POST'])
def upload_resume():
    if 'resume' not in request.files:
        return redirect(request.url)
    
    file = request.files['resume']
    if file and allowed_file(file.filename):
        student_id = session['user_id']
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = secure_filename(f"resume_student_{student_id}.{ext}")
        
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        
        student = db.session.get(Student, student_id)
        if student:
            student.resume = filename
            db.session.commit()
        
    return redirect(url_for('student_dashboard'))

# ---------------- Reject (Set Approved to False) ----------------
@app.route('/reject_student/<int:id>')
def reject_student(id):
    student = db.session.get(Student, id)
    if student:
        student.approved = False
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/reject_company/<int:id>')
def reject_company(id):
    company = db.session.get(Company, id)
    if company:
        company.approved = False
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/reject_job/<int:id>')
def reject_job(id):
    job = db.session.get(Job, id)
    if job:
        job.approved = False 
        db.session.commit()
    return redirect('/admin_dashboard')

# ---------------- Block (Permanent Delete) ----------------
@app.route('/block_student/<int:id>')
def block_student(id):
    student = db.session.get(Student, id)
    if student:
        db.session.delete(student)
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/block_company/<int:id>')
def block_company(id):
    company = db.session.get(Company, id)
    if company:
        db.session.delete(company)
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/block_job/<int:id>')
def block_job(id):
    job = db.session.get(Job, id)
    if job:
        db.session.delete(job)
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/delete_application/<int:id>')
def delete_application(id):
    if session.get('role') != 'admin':
        return redirect('/login')
    
    application = db.session.get(Application, id)
    if application:
        db.session.delete(application)
        db.session.commit()
    return redirect('/admin_dashboard')

@app.route('/delete_job/<int:id>')
def delete_job(id):
    user_id = session.get('user_id')
    if not user_id or session.get('role') != 'company':
        return redirect(url_for('login'))

    job_to_delete = Job.query.get(id) 

    if job_to_delete:
        if job_to_delete.company_id == user_id:
            db.session.delete(job_to_delete)
            db.session.commit()
        else:
           
            pass
    
    
    return redirect(url_for('company_dashboard'))

# ---------------- Edit Routes ----------------
@app.route('/edit_student/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
    student = db.session.get(Student, id)
    if request.method == 'POST':
        student.name = request.form['name']
        student.email = request.form['email']
        student.branch = request.form['branch']
        student.cgpa = request.form['cgpa']
        if request.form.get('password'):
            student.password = generate_password_hash(request.form['password'])
        db.session.commit()
        return redirect('/admin_dashboard')
    return render_template('edit_student.html', student=student)

@app.route('/edit_company/<int:id>', methods=['GET', 'POST'])
def edit_company(id):
    if session.get('role') != 'admin': return redirect('/login')
    company = db.session.get(Company, id)
    if request.method == 'POST':
        company.company_name = request.form['company_name']
        company.email = request.form['email']
        new_password = request.form.get('password')
        if new_password and new_password.strip() != "":
            company.password = generate_password_hash(new_password)
        db.session.commit()
        return redirect('/admin_dashboard')
    return render_template('edit_company.html', company=company)

@app.route('/edit_job/<int:id>', methods=['GET', 'POST'])
def edit_job(id):
    if session.get('role') != 'company':
        return redirect(url_for('login'))
        
    job = db.session.get(Job, id)
    # 1. Fetch the company object using the ID stored in the session
    company = db.session.get(Company, session.get('user_id'))
    
    # Security check
    if not job or job.company_id != company.company_id:
        return redirect(url_for('company_dashboard'))

    if request.method == 'POST':
        job.title = request.form['title']
        job.package = request.form['package']
        job.min_cgpa = float(request.form['min_cgpa'])
        job.deadline = request.form['deadline']
        job.eligible_branches = request.form['eligible_branches']
        job.description = request.form['description']
        job.approved = False 
        db.session.commit()
        return redirect(url_for('company_dashboard'))
        
    # 2. Pass BOTH job and company to the template
    return render_template('edit_job.html', job=job, company=company)

# ---------------- Student Edit Profile ----------------
@app.route('/student_profile', methods=['GET', 'POST'])
def student_profile():
    if session.get('role') != 'student':
        return redirect('/login')
    
    student = db.session.get(Student, session['user_id'])
    
    if request.method == 'POST':
        student.name = request.form['name']
        student.branch = request.form['branch']
        student.cgpa = float(request.form['cgpa'])
        
        # Only update password if a new one is provided
        new_pw = request.form.get('password')
        if new_pw:
            student.password = generate_password_hash(new_pw)
            
        db.session.commit()
        return redirect('/student_dashboard')
        
    return render_template('student_profile.html', student=student)

# ---------------- Company Edit Profile ----------------
@app.route('/company_profile', methods=['GET', 'POST'])
def company_profile():
    if session.get('role') != 'company':
        return redirect('/login')
    
    company = db.session.get(Company, session['user_id'])
    
    if request.method == 'POST':
        company.company_name = request.form['company_name']
        company.hr_contact = request.form['hr_contact']
        company.website = request.form['website']
        
        new_pw = request.form.get('password')
        if new_pw:
            company.password = generate_password_hash(new_pw)
            
        db.session.commit()
        return redirect('/company_dashboard')
        
    return render_template('company_profile.html', company=company)

# ---------------- Search ----------------
def get_approved_stats():
    return {
        'total_students': Student.query.filter_by(approved=True).count(),
        'total_companies': Company.query.filter_by(approved=True).count(),
        'total_drives': Job.query.filter_by(approved=True).count(),
        'total_apps': Application.query.join(Job).filter(Job.approved == True).count()
    }

@app.route('/search_students')
def search_students():
    if session.get('role') != 'admin': return redirect('/login')
    q = request.args.get('q', '')
    res = Student.query.filter((Student.name.ilike(f"%{q}%")) | (Student.student_id.ilike(f"%{q}%"))).all()
    return render_template('admin_dashboard.html', students=res, companies=Company.query.all(), jobs=Job.query.all(), stats=get_approved_stats())

@app.route('/search_companies')
def search_companies():
    if session.get('role') != 'admin': return redirect('/login')
    q = request.args.get('q', '')
    res = Company.query.filter((Company.company_name.ilike(f"%{q}%")) | (Company.company_id.ilike(f"%{q}%"))).all()
    return render_template('admin_dashboard.html', students=Student.query.all(), companies=res, jobs=Job.query.all(), stats=get_approved_stats())

@app.route('/apply/<int:job_id>', methods=['GET', 'POST'])
def apply(job_id):
    if session.get('role') != 'student':
        return redirect(url_for('home'))

    student = db.session.get(Student, session['user_id'])
    job = db.session.get(Job, job_id)

    if not student or not student.resume:
        return redirect(url_for('student_dashboard'))

    existing_app = Application.query.filter_by(student_id=student.student_id, job_id=job_id).first()
    if existing_app:
        return redirect(url_for('student_dashboard'))

    new_app = Application(student_id=student.student_id, job_id=job_id, status='Applied')
    db.session.add(new_app)
    db.session.commit()
    return redirect(url_for('student_dashboard'))

@app.route('/update_application/<int:app_id>/<string:status>')
def update_application(app_id, status):
    application = db.session.get(Application, app_id)
    if application and application.job.company_id == session['user_id']:
        application.status = status
        db.session.commit()
    return redirect(url_for('company_dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

if __name__ == "__main__":
    app.run(debug=True)