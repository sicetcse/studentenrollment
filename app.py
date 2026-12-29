import os
import sqlite3
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, url_for

SUBJECTS = {
    1: ["Mathematics I", "Physics", "Programming in Python", "Engineering Chemistry"],
    2: ["Data Structures", "Discrete Mathematics", "Digital Electronics", "Object-Oriented Programming"],
    3: ["Database Management Systems", "Operating Systems", "Computer Networks", "Design and Analysis of Algorithms"],
    4: ["Machine Learning", "Cloud Computing", "Cyber Security", "Software Engineering"],
}

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY", "development-only-change-me"), DATABASE=os.environ.get("DATABASE_PATH", "data/enrollment.db"))
    if test_config:
        app.config.update(test_config)
    path = Path(app.config["DATABASE"])
    path.parent.mkdir(parents=True, exist_ok=True)

    def db_connect():
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    with db_connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS students (
          student_id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL,
          college TEXT NOT NULL, year INTEGER NOT NULL CHECK(year BETWEEN 1 AND 4)
        );
        CREATE TABLE IF NOT EXISTS enrollments (
          student_id TEXT NOT NULL, subject TEXT NOT NULL,
          PRIMARY KEY(student_id, subject),
          FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );
        """)

    def form_values():
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        college = request.form.get("college", "").strip()
        try:
            year = int(request.form.get("year", ""))
        except ValueError:
            year = 0
        subjects = request.form.getlist("subjects")
        valid = (bool(name and email and college) and len(name) <= 150
                 and len(email) <= 254 and len(college) <= 150 and "@" in email
                 and year in SUBJECTS and bool(subjects)
                 and len(subjects) == len(set(subjects))
                 and all(s in SUBJECTS[year] for s in subjects))
        return valid, name, email, college, year, subjects

    @app.get("/")
    def index():
        with db_connect() as db:
            students = db.execute("SELECT * FROM students ORDER BY name, student_id").fetchall()
            rows = db.execute("SELECT student_id, subject FROM enrollments ORDER BY subject").fetchall()
        enrolled = {}
        for row in rows:
            enrolled.setdefault(row["student_id"], []).append(row["subject"])
        return render_template("index.html", students=students, enrolled=enrolled, subjects=SUBJECTS)

    @app.post("/students")
    def add_student():
        student_id = request.form.get("student_id", "").strip()
        valid, name, email, college, year, subjects = form_values()
        if not valid or not student_id or len(student_id) > 50:
            flash("Enter valid student details and select subjects for the chosen year.", "error")
            return redirect(url_for("index"))
        try:
            with db_connect() as db:
                db.execute("INSERT INTO students VALUES (?, ?, ?, ?, ?)", (student_id, name, email, college, year))
                db.executemany("INSERT INTO enrollments VALUES (?, ?)", [(student_id, s) for s in subjects])
        except sqlite3.IntegrityError:
            flash("Student ID already exists.", "error")
        else:
            flash("Student added successfully.", "success")
        return redirect(url_for("index"))

    @app.get("/students/<student_id>/edit")
    def edit_student(student_id):
        with db_connect() as db:
            student = db.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()
            enrolled = [row["subject"] for row in db.execute("SELECT subject FROM enrollments WHERE student_id = ?", (student_id,))]
        if student is None:
            flash("Student not found.", "error")
            return redirect(url_for("index"))
        return render_template("edit.html", student=student, enrolled=enrolled, subjects=SUBJECTS)

    @app.post("/students/<student_id>/edit")
    def update_student(student_id):
        valid, name, email, college, year, subjects = form_values()
        if not valid:
            flash("Enter valid details and subjects for the chosen year.", "error")
            return redirect(url_for("edit_student", student_id=student_id))
        with db_connect() as db:
            existing = db.execute("SELECT 1 FROM students WHERE student_id = ?", (student_id,)).fetchone()
            if existing is None:
                flash("Student not found.", "error")
                return redirect(url_for("index"))
            db.execute("UPDATE students SET name=?, email=?, college=?, year=? WHERE student_id=?", (name, email, college, year, student_id))
            db.execute("DELETE FROM enrollments WHERE student_id=?", (student_id,))
            db.executemany("INSERT INTO enrollments VALUES (?, ?)", [(student_id, s) for s in subjects])
        flash("Student updated successfully.", "success")
        return redirect(url_for("index"))

    @app.post("/students/<student_id>/delete")
    def delete_student(student_id):
        with db_connect() as db:
            cursor = db.execute("DELETE FROM students WHERE student_id=?", (student_id,))
        flash("Student deleted successfully." if cursor.rowcount else "Student not found.", "success" if cursor.rowcount else "error")
        return redirect(url_for("index"))

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app

app = create_app()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
