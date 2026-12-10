
from flask import Flask, render_template, request, redirect, url_for
from db import get_connection

app = Flask(__name__)


# HOME DASHBOARD
@app.route("/")
def home():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT COUNT(*) AS total FROM students")
        total_students = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM books")
        total_books = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM issue
            WHERE status = 'Issued'
        """)
        issued_books = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM fine
            WHERE payment_status = 'Unpaid'
        """)
        unpaid_fines = cursor.fetchone()["total"]

        return render_template(
            "index.html",
            total_students=total_students,
            total_books=total_books,
            issued_books=issued_books,
            unpaid_fines=unpaid_fines
        )

    finally:
        cursor.close()
        connection.close()


# BOOKS MANAGEMENT PAGE
@app.route("/books", methods=["GET", "POST"])
def books():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        if request.method == "POST":
            title = request.form["title"]
            author = request.form["author"]
            publisher = request.form["publisher"]
            price = request.form["price"]
            quantity = request.form["quantity"]

            cursor.execute("""
                INSERT INTO books
                (title, author, publisher, price, quantity)
                VALUES (%s, %s, %s, %s, %s)
            """, (title, author, publisher, price, quantity))

            connection.commit()
            return redirect(url_for("books"))

        search = request.args.get("search", "")

        if search:
            cursor.execute("""
                SELECT * FROM books
                WHERE title LIKE %s
                ORDER BY book_id
            """, ("%" + search + "%",))
        else:
            cursor.execute("""
                SELECT * FROM books
                ORDER BY book_id
            """)

        book_list = cursor.fetchall()

        return render_template(
            "books.html",
            books=book_list,
            search=search
        )

    finally:
        cursor.close()
        connection.close()


# DELETE BOOK
@app.route("/delete_book/<int:book_id>", methods=["POST"])
def delete_book(book_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM books WHERE book_id = %s",
            (book_id,)
        )
        connection.commit()

    except Exception as error:
        connection.rollback()
        print("Book deletion failed:", error)

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("books"))


# STUDENTS MANAGEMENT PAGE
@app.route("/students", methods=["GET", "POST"])
def students():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        message = request.args.get("message", "")

        # ADD NEW STUDENT
        if request.method == "POST":
            name = request.form["name"]
            usn = request.form["usn"]
            department = request.form["department"]
            phone = request.form["phone"]

            try:
                cursor.execute("""
                    INSERT INTO students
                    (name, usn, department, phone)
                    VALUES (%s, %s, %s, %s)
                """, (name, usn, department, phone))

                connection.commit()

                return redirect(url_for(
                    "students",
                    message="Student added successfully!"
                ))

            except Exception as error:
                connection.rollback()
                print("Student insertion failed:", error)

                return redirect(url_for(
                    "students",
                    message="Could not add student. Check whether the USN already exists."
                ))

        # SEARCH STUDENTS BY NAME OR USN
        search = request.args.get("search", "")

        if search:
            cursor.execute("""
                SELECT * FROM students
                WHERE name LIKE %s OR usn LIKE %s
                ORDER BY student_id
            """, ("%" + search + "%", "%" + search + "%"))
        else:
            cursor.execute("""
                SELECT * FROM students
                ORDER BY student_id
            """)

        student_list = cursor.fetchall()

        return render_template(
            "students.html",
            students=student_list,
            search=search,
            message=message
        )

    finally:
        cursor.close()
        connection.close()


# DELETE STUDENT
@app.route("/delete_student/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM students WHERE student_id = %s",
            (student_id,)
        )

        connection.commit()
        message = "Student deleted successfully!"

    except Exception as error:
        connection.rollback()
        print("Student deletion failed:", error)
        message = "Cannot delete this student because an issue record may be linked to them."

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("students", message=message))


# BOOK ISSUE AND RETURN MANAGEMENT
@app.route("/issues", methods=["GET", "POST"])
def issues():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        message = request.args.get("message", "")

        # ISSUE A BOOK
        if request.method == "POST":
            student_id = request.form["student_id"]
            book_id = request.form["book_id"]
            issue_date = request.form["issue_date"]
            due_date = request.form["due_date"]

            try:
                # Check available book quantity
                cursor.execute("""
                    SELECT quantity
                    FROM books
                    WHERE book_id = %s
                """, (book_id,))

                book = cursor.fetchone()

                if not book or book["quantity"] <= 0:
                    return redirect(url_for(
                        "issues",
                        message="Book is not available."
                    ))

                if due_date < issue_date:
                    return redirect(url_for(
                        "issues",
                        message="Due date cannot be before issue date."
                    ))

                # Reduce available quantity
                cursor.execute("""
                    UPDATE books
                    SET quantity = quantity - 1
                    WHERE book_id = %s AND quantity > 0
                """, (book_id,))

                if cursor.rowcount == 0:
                    connection.rollback()

                    return redirect(url_for(
                        "issues",
                        message="Book is not available."
                    ))

                # Insert issue record
                cursor.execute("""
                    INSERT INTO issue
                    (student_id, book_id, issue_date, due_date, status)
                    VALUES (%s, %s, %s, %s, 'Issued')
                """, (student_id, book_id, issue_date, due_date))

                connection.commit()

                return redirect(url_for(
                    "issues",
                    message="Book issued successfully!"
                ))

            except Exception as error:
                connection.rollback()
                print("Book issue failed:", error)

                return redirect(url_for(
                    "issues",
                    message="Could not issue book. Please check the details."
                ))

        # LOAD STUDENTS FOR DROPDOWN
        cursor.execute("""
            SELECT student_id, name, usn
            FROM students
            ORDER BY name
        """)
        student_list = cursor.fetchall()

        # LOAD AVAILABLE BOOKS
        cursor.execute("""
            SELECT book_id, title, quantity
            FROM books
            WHERE quantity > 0
            ORDER BY title
        """)
        book_list = cursor.fetchall()

        # DISPLAY ISSUE RECORDS
        cursor.execute("""
            SELECT
                issue.issue_id,
                students.name,
                students.usn,
                books.title,
                issue.issue_date,
                issue.due_date,
                issue.return_date,
                issue.status,
                fine.amount,
                fine.payment_status
            FROM issue
            INNER JOIN students
                ON issue.student_id = students.student_id
            INNER JOIN books
                ON issue.book_id = books.book_id
            LEFT JOIN fine
                ON issue.issue_id = fine.issue_id
            ORDER BY issue.issue_id DESC
        """)

        issue_list = cursor.fetchall()

        return render_template(
            "issues.html",
            students=student_list,
            books=book_list,
            issues=issue_list,
            message=message
        )

    finally:
        cursor.close()
        connection.close()


# RETURN A BOOK AND CALCULATE FINE
@app.route("/return_book/<int:issue_id>", methods=["POST"])
def return_book(issue_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Check whether the book is currently issued
        cursor.execute("""
            SELECT book_id, due_date, status
            FROM issue
            WHERE issue_id = %s
            FOR UPDATE
        """, (issue_id,))

        record = cursor.fetchone()

        if not record or record["status"] != "Issued":
            connection.rollback()

            return redirect(url_for(
                "issues",
                message="This book is already returned or the issue does not exist."
            ))

        # Get today's date from TiDB
        cursor.execute("SELECT CURDATE() AS today")
        today = cursor.fetchone()["today"]

        # Calculate late days
        late_days = (today - record["due_date"]).days

        # Fine is Rs. 10 per late day
        fine_amount = max(0, late_days) * 10

        # Update issue status and return date
        cursor.execute("""
            UPDATE issue
            SET status = 'Returned',
                return_date = %s
            WHERE issue_id = %s
              AND status = 'Issued'
        """, (today, issue_id))

        if cursor.rowcount == 0:
            connection.rollback()

            return redirect(url_for(
                "issues",
                message="This book has already been returned."
            ))

        # Restore available book quantity
        cursor.execute("""
            UPDATE books
            SET quantity = quantity + 1
            WHERE book_id = %s
        """, (record["book_id"],))

        # Insert or update fine only when the book is late
        if fine_amount > 0:

            cursor.execute("""
                SELECT fine_id, payment_status
                FROM fine
                WHERE issue_id = %s
            """, (issue_id,))

            existing_fine = cursor.fetchone()

            if existing_fine:
                # Update the amount only if the fine is unpaid
                if existing_fine["payment_status"] == "Unpaid":
                    cursor.execute("""
                        UPDATE fine
                        SET amount = %s
                        WHERE issue_id = %s
                    """, (fine_amount, issue_id))

            else:
                # Create a new unpaid fine
                cursor.execute("""
                    INSERT INTO fine
                    (issue_id, amount, payment_status)
                    VALUES (%s, %s, 'Unpaid')
                """, (issue_id, fine_amount))

        connection.commit()

        if fine_amount > 0:
            message = (
                f"Book returned successfully! "
                f"Late by {late_days} days. Fine: Rs. {fine_amount}"
            )
        else:
            message = "Book returned successfully! No fine."

    except Exception as error:
        connection.rollback()
        print("Book return failed:", error)
        message = "Could not return the book. Please check the error."

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("issues", message=message))


if __name__ == "__main__":
    app.run(debug=True)
