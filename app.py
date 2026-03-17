import os
import secrets
from datetime import datetime
from PIL import Image
from flask import Flask, render_template, url_for, flash, redirect, request, abort
from config import Config
from models import db, User, Event, Registration
from forms import RegistrationForm, LoginForm, EventForm
from flask_login import LoginManager, login_user, current_user, logout_user, login_required
from flask_bcrypt import Bcrypt

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

with app.app_context():
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def save_picture(form_picture):
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_picture.filename)
    picture_fn = random_hex + f_ext
    picture_path = os.path.join(app.config['UPLOAD_FOLDER'], picture_fn)
    
    # Save image without forcing resize, but resize limit to 1920x1080 for web efficiency
    i = Image.open(form_picture)
    i.thumbnail((1920, 1080))
    i.save(picture_path)
    
    return picture_fn

@app.route("/")
@app.route("/dashboard")
def dashboard():
    today = datetime.today().date()
    # Stats
    total_events = Event.query.count()
    upcoming_events = Event.query.filter(Event.date >= today).count()
    registered_users = User.query.count()
    
    events_attending = 0
    if current_user.is_authenticated:
        events_attending = Registration.query.filter_by(user_id=current_user.id).count()

    # Upcoming events grid (limit to 6)
    upcoming_events_list = Event.query.filter(Event.date >= today).order_by(Event.date.asc()).limit(6).all()

    return render_template('dashboard.html', 
                           total_events=total_events,
                           upcoming_events_count=upcoming_events,
                           registered_users=registered_users,
                           events_attending=events_attending,
                           upcoming_events_list=upcoming_events_list)

@app.route("/register", methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Your account has been created! You are now able to log in', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', title='Register', form=form)

@app.route("/login", methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            next_page = request.args.get('next')
            flash('Login Successful!', 'success')
            return redirect(next_page) if next_page else redirect(url_for('dashboard'))
        else:
            flash('Login Unsuccessful. Please check email and password', 'danger')
    return render_template('login.html', title='Login', form=form)

@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('dashboard'))

@app.route("/profile")
@login_required
def profile():
    my_registrations = Registration.query.filter_by(user_id=current_user.id).all()
    my_events = Event.query.filter_by(organizer_id=current_user.id).all()
    return render_template('profile.html', title='Profile', user=current_user, my_registrations=my_registrations, my_events=my_events)

@app.route("/events")
def events():
    search_query = request.args.get('q', '')
    date_filter = request.args.get('date', '')
    location_filter = request.args.get('location', '')

    query = Event.query
    
    if search_query:
        query = query.filter(Event.title.ilike(f'%{search_query}%'))
    if date_filter:
        try:
            query = query.filter(Event.date == datetime.strptime(date_filter, '%Y-%m-%d').date())
        except ValueError:
            pass # Ignore invalid date formats
    if location_filter:
        query = query.filter(Event.location.ilike(f'%{location_filter}%'))

    events_list = query.order_by(Event.date.desc()).all()
    
    return render_template('events.html', events=events_list, title='All Events')

@app.route("/event/new", methods=['GET', 'POST'])
@login_required
def create_event():
    form = EventForm()
    if form.validate_on_submit():
        event = Event(title=form.title.data, 
                      description=form.description.data, 
                      date=form.date.data,
                      time=form.time.data,
                      location=form.location.data,
                      organizer_id=current_user.id,
                      max_attendees=form.max_attendees.data or 0)
        if form.banner_image.data:
            picture_file = save_picture(form.banner_image.data)
            event.banner_image = picture_file
            
        db.session.add(event)
        db.session.commit()
        flash('Your event has been created!', 'success')
        return redirect(url_for('event_detail', event_id=event.id))
    return render_template('create_event.html', title='New Event', form=form, legend='Create Event')

@app.route("/event/<int:event_id>")
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)
    is_joined = False
    if current_user.is_authenticated:
        is_joined = Registration.query.filter_by(user_id=current_user.id, event_id=event.id).first() is not None
        
    return render_template('event_detail.html', title=event.title, event=event, is_joined=is_joined)

@app.route("/event/<int:event_id>/update", methods=['GET', 'POST'])
@login_required
def update_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.organizer_id != current_user.id:
        abort(403)
    form = EventForm()
    if form.validate_on_submit():
        if form.banner_image.data:
            picture_file = save_picture(form.banner_image.data)
            event.banner_image = picture_file
        event.title = form.title.data
        event.description = form.description.data
        event.date = form.date.data
        event.time = form.time.data
        event.location = form.location.data
        event.max_attendees = form.max_attendees.data or 0
        db.session.commit()
        flash('Your event has been updated!', 'success')
        return redirect(url_for('event_detail', event_id=event.id))
    elif request.method == 'GET':
        form.title.data = event.title
        form.description.data = event.description
        form.date.data = event.date
        form.time.data = event.time
        form.location.data = event.location
        form.max_attendees.data = event.max_attendees
    return render_template('create_event.html', title='Update Event', form=form, legend='Update Event')

@app.route("/event/<int:event_id>/delete", methods=['POST'])
@login_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.organizer_id != current_user.id:
        abort(403)
    db.session.delete(event)
    db.session.commit()
    flash('Your event has been deleted!', 'success')
    return redirect(url_for('dashboard'))

@app.route("/event/<int:event_id>/join", methods=['POST'])
@login_required
def join_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.is_full():
        flash('This event is already full.', 'danger')
        return redirect(url_for('event_detail', event_id=event.id))
        
    registration = Registration.query.filter_by(user_id=current_user.id, event_id=event.id).first()
    if registration:
        flash('You are already registered for this event.', 'info')
    else:
        new_registration = Registration(user_id=current_user.id, event_id=event.id)
        db.session.add(new_registration)
        db.session.commit()
        flash('You have successfully joined the event!', 'success')
    return redirect(url_for('event_detail', event_id=event.id))

@app.route("/event/<int:event_id>/leave", methods=['POST'])
@login_required
def leave_event(event_id):
    event = Event.query.get_or_404(event_id)
    registration = Registration.query.filter_by(user_id=current_user.id, event_id=event.id).first()
    if registration:
        db.session.delete(registration)
        db.session.commit()
        flash('You have left the event.', 'success')
    return redirect(url_for('event_detail', event_id=event.id))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
