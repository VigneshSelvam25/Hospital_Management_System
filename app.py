from flask import Flask, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, date, time as dtime

app = Flask(__name__)
app.secret_key = "hospital_secret_key_vky"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///hospital.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ------------------ MODELS ------------------
class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    
class Doctor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    specialization = db.Column(db.String(100))
    availability = db.Column(db.String(50))  # optional free-text
    experience = db.Column(db.Integer, default=0)
    blacklisted = db.Column(db.Boolean, default=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    department = db.relationship('Department', backref='doctors')

    # Cascade delete related availabilities and appointments on doctor deletion
    availabilities = db.relationship(
        'DoctorAvailability',
        backref='doctor',
        cascade='all, delete-orphan'
    )
    appointments = db.relationship(
        'Appointment',
        backref='doctor',
        cascade='all, delete-orphan'
    )



class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'))
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'))
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)
    status = db.Column(db.String(20), default='Booked')
    patient = db.relationship('Patient', backref='appointments')

class Treatment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'))
    diagnosis = db.Column(db.String(250))
    prescription = db.Column(db.String(250))
    notes = db.Column(db.Text)
    medicines = db.Column(db.String(250))
    appointment = db.relationship('Appointment', backref='treatments')

class DoctorAvailability(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    morning_slot = db.Column(db.Boolean, default=False)
    evening_slot = db.Column(db.Boolean, default=False)

# ------------------ ROUTES ------------------

@app.route('/')
def home():
    return render_template('choose_role.html')

# ---------------- AUTH ----------------
@app.route('/login/<role>', methods=['GET', 'POST'])
def login(role):
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Admin (static)
        if role == 'admin':
            if username == "admin" and password == "admin123":
                session['user'] = 'admin'
                session['role'] = 'admin'
                flash("Admin logged in successfully!", "success")
                return redirect(url_for('admin_dashboard'))
            flash("Invalid admin credentials!", "danger")
            return redirect(url_for('login', role='admin'))

        if role == 'doctor':
            user = Doctor.query.filter_by(username=username).first()
            if user and check_password_hash(user.password, password):
                session['user'] = user.username
                session['role'] = 'doctor'
                flash(f"Welcome Dr. {user.name}!", "success")
                return redirect(url_for('doctor_dashboard'))
            else:
                flash("Invalid credentials", "danger")
                return redirect(url_for('login', role='doctor'))

        if role == 'patient':
            user = Patient.query.filter_by(username=username).first()
            if user and check_password_hash(user.password, password):
                session['user'] = user.username
                session['role'] = 'patient'
                flash(f"Welcome {user.name}!", "success")
                return redirect(url_for('patient_dashboard'))
            else:
                flash("Invalid credentials", "danger")
                return redirect(url_for('login', role='patient'))

    return render_template('login.html', role=role)

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for('home'))


@app.route('/register/<role>', methods=['GET', 'POST'])
def register(role):
    if request.method == 'POST':
        username = request.form['username'].strip()
        raw_password = request.form['password']
        password = generate_password_hash(raw_password)
        name = request.form['name'].strip()
        source = request.args.get('source')  # detect if admin is calling it

        if role == 'doctor':
            specialization = request.form.get('specialization')
            experience = request.form.get('experience') or 0
            department_name = request.form.get('department') or None

            if Doctor.query.filter_by(username=username).first():
                flash("Username already exists for doctor!", "warning")
                # if admin used it, stay on admin page
                if source == 'admin':
                    return redirect(url_for('admin_dashboard'))
                return redirect(url_for('register', role='doctor'))

            dep = None
            if department_name:
                dep = Department.query.filter_by(name=department_name).first()
                if not dep:
                    dep = Department(name=department_name)
                    db.session.add(dep)
                    db.session.commit()

            new_doctor = Doctor(
                username=username, password=password, name=name,
                specialization=specialization,
                experience=int(experience), department=dep
            )
            db.session.add(new_doctor)
            db.session.commit()

            if source == 'admin':
                flash("Doctor added successfully by Admin.", "success")
                return redirect(url_for('admin_dashboard'))
            else:
                flash("Doctor registered successfully! Please login.", "success")
                return redirect(url_for('login', role='doctor'))

        elif role == 'patient':
            age = request.form.get('age')
            gender = request.form.get('gender')

            if Patient.query.filter_by(username=username).first():
                flash("Username already exists for patient!", "warning")
                return redirect(url_for('register', role='patient'))

            new_patient = Patient(username=username, password=password, name=name,
                                  age=int(age) if age else None, gender=gender)
            db.session.add(new_patient)
            db.session.commit()
            flash("Patient registered successfully! Please login.", "success")
            return redirect(url_for('login', role='patient'))

    return render_template('register.html', role=role)


# ------------------ DASHBOARDS ------------------
@app.route('/dashboard/<role>')
def dashboard(role):
    user = session.get('user')
    return render_template('dashboard.html', role=role, user=user)


# ------------------ ADMIN ROUTES ------------------
@app.route('/admin')
def admin_dashboard():
    if session.get('role') != 'admin':
        flash("Please login as admin to view this page.", "warning")
        return redirect(url_for('login', role='admin'))

    query = request.args.get('q', '').strip()  # get search term

    # Filter doctors by name or specialization
    if query:
        doctors = Doctor.query.filter(
            (Doctor.name.ilike(f"%{query}%")) |
            (Doctor.specialization.ilike(f"%{query}%")) |
            (Doctor.username.ilike(f"%{query}%"))
        ).order_by(Doctor.name).all()

        patients = Patient.query.filter(
            (Patient.name.ilike(f"%{query}%")) |
            (Patient.username.ilike(f"%{query}%"))
        ).order_by(Patient.name).all()

        departments = Department.query.filter(
            Department.name.ilike(f"%{query}%")
        ).order_by(Department.name).all()
    else:
        doctors = Doctor.query.order_by(Doctor.name).all()
        patients = Patient.query.order_by(Patient.name).all()
        departments = Department.query.order_by(Department.name).all()

    upcoming = Appointment.query.filter_by(status='Booked').order_by(Appointment.date, Appointment.time).all()

    return render_template('admin_dashboard.html',
                           doctors=doctors, patients=patients,
                           upcoming=upcoming, departments=departments)


@app.route('/admin/add_doctor', methods=['POST'])
def add_doctor():
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))

    name = request.form['name'].strip()
    username = request.form['username'].strip()
    raw_password = request.form['password']
    password = generate_password_hash(raw_password)
    specialization = request.form.get('specialization')
    availability = request.form.get('availability')
    experience = int(request.form.get('experience') or 0)
    department_name = request.form.get('department')

    if Doctor.query.filter_by(username=username).first():
        flash("Doctor username already exists.", "warning")
        return redirect(url_for('admin_dashboard'))

    dep = None
    if department_name:
        dep = Department.query.filter_by(name=department_name).first()
        if not dep:
            dep = Department(name=department_name)
            db.session.add(dep)
            db.session.commit()

    new_doc = Doctor(name=name, username=username, password=password,
                     specialization=specialization, availability=availability,
                     experience=experience, department=dep)
    db.session.add(new_doc)
    db.session.commit()
    flash("Doctor added successfully.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/edit_doctor/<int:doc_id>', methods=['GET', 'POST'])
def edit_doctor(doc_id):
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))

    doc = Doctor.query.get_or_404(doc_id)
    if request.method == 'POST':
        doc.name = request.form['name'].strip()
        doc.specialization = request.form.get('specialization')
        doc.availability = request.form.get('availability')
        doc.experience = int(request.form.get('experience') or 0)
        department_name = request.form.get('department')
        if department_name:
            dep = Department.query.filter_by(name=department_name).first()
            if not dep:
                dep = Department(name=department_name)
                db.session.add(dep)
                db.session.commit()
            doc.department = dep
        db.session.commit()
        flash("Doctor updated successfully.", "success")
        return redirect(url_for('admin_dashboard'))

    departments = Department.query.order_by(Department.name).all()
    return render_template('edit_doctor.html', doc=doc, departments=departments)

@app.route('/admin/delete_doctor/<int:doc_id>', methods=['POST'])
def delete_doctor(doc_id):
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))

    doc = Doctor.query.get_or_404(doc_id)

    # Delete related DoctorAvailability entries
    DoctorAvailability.query.filter_by(doctor_id=doc.id).delete()
    # Delete related Appointment entries
    Appointment.query.filter_by(doctor_id=doc.id).delete()

    db.session.delete(doc)
    db.session.commit()

    flash("Doctor deleted.", "success")
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/toggle_blacklist/<int:doc_id>', methods=['POST'])
def toggle_blacklist(doc_id):
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))

    doc = Doctor.query.get_or_404(doc_id)
    doc.blacklisted = not doc.blacklisted
    db.session.commit()
    flash("Doctor blacklist status updated.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/view_patient_history/<int:patient_id>')
def view_patient_history_admin(patient_id):
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))

    patient = Patient.query.get_or_404(patient_id)
    appts = Appointment.query.filter_by(patient_id=patient.id).order_by(Appointment.date.desc(), Appointment.time).all()
    return render_template('patient_history.html', patient=patient, appointments=appts)

@app.route('/admin/change_appointment_status/<int:appt_id>', methods=['POST'])
def change_appointment_status(appt_id):
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))
    new_status = request.form.get('status')
    appt = Appointment.query.get_or_404(appt_id)
    appt.status = new_status
    db.session.commit()
    flash("Appointment status updated.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_patient/<int:patient_id>', methods=['POST'])
def delete_patient(patient_id):
    if session.get('role') != 'admin':
        flash("Unauthorized", "danger")
        return redirect(url_for('home'))
    p = Patient.query.get_or_404(patient_id)
    db.session.delete(p)
    db.session.commit()
    flash("Patient deleted.", "success")
    return redirect(url_for('admin_dashboard'))


# ------------------ DOCTOR ROUTES ------------------
@app.route('/doctor_dashboard')
def doctor_dashboard():
    if session.get('role') != 'doctor' or not session.get('user'):
        flash("Please login as doctor to view this page.", "warning")
        return redirect(url_for('login', role='doctor'))

    doctor = Doctor.query.filter_by(username=session.get('user')).first()
    if not doctor:
        flash("Doctor account not found.", "danger")
        return redirect(url_for('login', role='doctor'))

    today = datetime.today().date()
    upcoming = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.status == 'Booked',
        Appointment.date >= today
    ).order_by(Appointment.date, Appointment.time).all()

    assigned_patients = Patient.query.join(Appointment).filter(Appointment.doctor_id == doctor.id).distinct().all()

    next_7_days = [today + timedelta(days=i) for i in range(7)]
    avail_entries = DoctorAvailability.query.filter(DoctorAvailability.doctor_id == doctor.id,
                                                    DoctorAvailability.date.in_(next_7_days)).all()
    availability_map = {entry.date: entry for entry in avail_entries}

    return render_template('doctor_dashboard.html',
                           doctor=doctor,
                           upcoming=upcoming,
                           assigned_patients=assigned_patients,
                           next_7_days=next_7_days,
                           availability_map=availability_map)

@app.route('/update_patient_history/<int:appointment_id>', methods=['GET', 'POST'])
def update_patient_history(appointment_id):
    if session.get('role') != 'doctor' or not session.get('user'):
        flash("Please login as doctor to update history.", "warning")
        return redirect(url_for('login', role='doctor'))

    appt = Appointment.query.get_or_404(appointment_id)
    doctor = Doctor.query.filter_by(username=session.get('user')).first()
    if not doctor:
        flash("Doctor account not found.", "danger")
        return redirect(url_for('login', role='doctor'))

    # --- SECURITY: Prevent other doctors from editing this patient's history ---
    if appt.doctor_id != doctor.id:
        flash("Unauthorized to update this appointment.", "danger")
        return redirect(url_for('doctor_dashboard'))

    # --- Handle form submission ---
    if request.method == 'POST':
        diagnosis = request.form.get('diagnosis')
        prescription = request.form.get('prescription')
        notes = request.form.get('notes')
        medicines = request.form.get('medicines')
        visit_type = request.form.get('visit_type')
        tests_done = request.form.get('tests_done')

        # Create or update treatment record
        treatment = Treatment(
            appointment_id=appt.id,
            diagnosis=diagnosis,
            prescription=prescription,
            notes=notes,
            medicines=medicines
        )

        appt.status = 'Completed'
        db.session.add(treatment)
        db.session.commit()

        flash("Patient history saved and appointment marked as Completed.", "success")
        return redirect(url_for('doctor_dashboard'))

    # --- Render the page properly ---
    patient = Patient.query.get(appt.patient_id)
    doctor = Doctor.query.get(appt.doctor_id)
    return render_template('update_patient_history.html',
                           appointment=appt,
                           patient=patient,
                           doctor=doctor)

@app.route('/mark_complete/<int:appt_id>', methods=['POST'])
def mark_complete(appt_id):
    if session.get('role') != 'doctor' or not session.get('user'):
        flash("Please login as doctor to perform this action.", "warning")
        return redirect(url_for('login', role='doctor'))

    appt = Appointment.query.get_or_404(appt_id)
    doctor = Doctor.query.filter_by(username=session.get('user')).first()
    if appt.doctor_id != doctor.id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for('doctor_dashboard'))

    appt.status = 'Completed'
    db.session.commit()
    flash("Appointment marked as Completed.", "success")
    return redirect(url_for('doctor_dashboard'))

@app.route('/cancel_appointment/<int:appt_id>', methods=['POST'])
def cancel_appointment(appt_id):
    if session.get('role') != 'doctor' or not session.get('user'):
        flash("Please login as doctor to perform this action.", "warning")
        return redirect(url_for('login', role='doctor'))

    appt = Appointment.query.get_or_404(appt_id)
    doctor = Doctor.query.filter_by(username=session.get('user')).first()
    if appt.doctor_id != doctor.id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for('doctor_dashboard'))

    appt.status = 'Cancelled'
    db.session.commit()
    flash("Appointment cancelled.", "success")
    return redirect(url_for('doctor_dashboard'))

@app.route('/doctor/update_availability', methods=['POST'])
def update_availability():
    if session.get('role') != 'doctor' or not session.get('user'):
        flash("Please login as doctor to perform this action.", "warning")
        return redirect(url_for('login', role='doctor'))

    doctor = Doctor.query.filter_by(username=session.get('user')).first()
    if not doctor:
        flash("Doctor not found.", "danger")
        return redirect(url_for('login', role='doctor'))

    # Process posted checkboxes for next 7 days
    today = datetime.today().date()
    next_7 = [today + timedelta(days=i) for i in range(7)]

    for day in next_7:
        morning_key = f"avail_{day.strftime('%Y-%m-%d')}_morning"
        evening_key = f"avail_{day.strftime('%Y-%m-%d')}_evening"
        avail = DoctorAvailability.query.filter_by(doctor_id=doctor.id, date=day).first()
        morning_checked = morning_key in request.form
        evening_checked = evening_key in request.form

        if not avail and (morning_checked or evening_checked):
            avail = DoctorAvailability(doctor_id=doctor.id, date=day,
                                       morning_slot=morning_checked, evening_slot=evening_checked)
            db.session.add(avail)
        elif avail:
            avail.morning_slot = morning_checked
            avail.evening_slot = evening_checked

    db.session.commit()
    flash("Availability updated.", "success")
    return redirect(url_for('doctor_dashboard'))

# ------------------ PATIENT ROUTES ------------------

@app.route('/patient_dashboard')
def patient_dashboard():
    if session.get('role') != 'patient' or not session.get('user'):
        flash("Please login as patient to view this page.", "warning")
        return redirect(url_for('login', role='patient'))

    patient = Patient.query.filter_by(username=session.get('user')).first()
    if not patient:
        flash("Patient account not found.", "danger")
        return redirect(url_for('login', role='patient'))

    # departments for browsing
    departments = Department.query.order_by(Department.name).all()

    # upcoming appointments for this patient
    upcoming = Appointment.query.filter_by(patient_id=patient.id).filter(
        Appointment.status == 'Booked', Appointment.date >= datetime.today().date()
    ).order_by(Appointment.date, Appointment.time).all()

    return render_template('patient_dashboard.html', patient=patient, departments=departments, upcoming=upcoming)

@app.route('/department/<int:dept_id>')
def department_details(dept_id):
    if session.get('role') != 'patient' and session.get('role') != 'admin' and session.get('role') != 'doctor':
        flash("Please login to view department details.", "warning")
        return redirect(url_for('login', role='patient'))

    dept = Department.query.get_or_404(dept_id)
    doctors = Doctor.query.filter_by(department_id=dept_id, blacklisted=False).order_by(Doctor.name).all()

    return render_template('department_details.html', dept=dept, doctors=doctors)

@app.route('/doctor_availability/<int:doctor_id>', methods=['GET', 'POST'])
def doctor_availability(doctor_id):
    # any logged-in patient can view (or admin/doctor)
    if session.get('role') not in ['patient', 'admin', 'doctor']:
        flash("Please login to view availability.", "warning")
        return redirect(url_for('login', role='patient'))

    doc = Doctor.query.get_or_404(doctor_id)
    today = datetime.today().date()
    next_7_days = [today + timedelta(days=i) for i in range(7)]
    avail_entries = DoctorAvailability.query.filter(DoctorAvailability.doctor_id == doc.id,
                                                    DoctorAvailability.date.in_(next_7_days)).all()
    availability_map = {entry.date: entry for entry in avail_entries}

    if request.method == 'POST':
        if session.get('role') != 'patient':
            flash("Only patients can book appointments here.", "warning")
            return redirect(url_for('doctor_availability', doctor_id=doctor_id))

        patient = Patient.query.filter_by(username=session.get('user')).first()
        date_str = request.form.get('date')
        slot = request.form.get('slot')  # 'morning' or 'evening'
        if not date_str or not slot:
            flash("Invalid booking data.", "danger")
            return redirect(url_for('doctor_availability', doctor_id=doctor_id))

        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        avail = DoctorAvailability.query.filter_by(doctor_id=doc.id, date=date_obj).first()
        if not avail:
            flash("Selected date not available by doctor.", "danger")
            return redirect(url_for('doctor_availability', doctor_id=doctor_id))

        if slot == 'morning' and not avail.morning_slot:
            flash("Morning slot not available.", "danger")
            return redirect(url_for('doctor_availability', doctor_id=doctor_id))
        if slot == 'evening' and not avail.evening_slot:
            flash("Evening slot not available.", "danger")
            return redirect(url_for('doctor_availability', doctor_id=doctor_id))

        # map slot to time (you can adjust the times as needed)
        slot_time = dtime(9, 0) if slot == 'morning' else dtime(16, 0)

        # prevent double-booking same doctor/date/time
        existing = Appointment.query.filter_by(doctor_id=doc.id, date=date_obj, time=slot_time, status='Booked').first()
        if existing:
            flash("Slot already booked. Try another slot.", "warning")
            return redirect(url_for('doctor_availability', doctor_id=doctor_id))

        new_appt = Appointment(patient_id=patient.id, doctor_id=doc.id, date=date_obj, time=slot_time, status='Booked')
        db.session.add(new_appt)
        db.session.commit()
        flash("Appointment booked successfully!", "success")
        return redirect(url_for('patient_dashboard'))

    return render_template('doctor_availability.html', doctor=doc, next_7_days=next_7_days, availability_map=availability_map)


@app.route('/patient_history/<int:patient_id>')
def view_patient_history(patient_id):
    allowed = False
    role = session.get('role') 

    if role == 'admin':
        allowed = True
    elif role == 'doctor':
        allowed = True
    elif role == 'patient' and session.get('user'):
        pat = Patient.query.filter_by(username=session.get('user')).first()
        if pat and pat.id == patient_id:
            allowed = True

    if not allowed:
        flash("Unauthorized to view patient history.", "danger")
        return redirect(url_for('home'))

    patient = Patient.query.get_or_404(patient_id)
    appts = Appointment.query.filter_by(patient_id=patient.id).order_by(Appointment.date.desc(), Appointment.time).all()

    return render_template('patient_history.html', patient=patient, appointments=appts, user_role=role)


# ------------------ RUN ------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)