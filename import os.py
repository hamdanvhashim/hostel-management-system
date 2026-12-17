import os
from datetime import date

import mysql.connector
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "hostel_db"),
    )


def fetch(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params, success):
    try:
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.execute(sql, params)
            conn.commit()
            st.success(success)
        finally:
            conn.close()
    except mysql.connector.Error as e:
        st.error(f"Database error: {e.msg}")


def allot_room(student_id, room_id, allot_date):
    conn = get_connection()
    try:
        cur = conn.cursor()
        # Lock the room so two users cannot take the last bed together
        cur.execute("SELECT Capacity FROM Room WHERE Room_ID=%s FOR UPDATE", (room_id,))
        capacity = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(*) FROM Allocation WHERE Room_ID=%s AND Release_Date IS NULL",
            (room_id,),
        )
        if cur.fetchone()[0] >= capacity:
            conn.rollback()
            st.error("This room is full.")
            return
        cur.execute(
            "INSERT INTO Allocation (Student_ID, Room_ID, Allotment_Date) VALUES (%s,%s,%s)",
            (student_id, room_id, allot_date),
        )
        conn.commit()
        st.success("Room allotted.")
    except mysql.connector.Error as e:
        conn.rollback()
        if e.errno == 1062:  # duplicate Active_Student
            st.error("This student already has a room.")
        else:
            st.error(f"Database error: {e.msg}")
    finally:
        conn.close()


def show(rows):
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.info("No records yet.")


def pick(label, rows, key):
    names = {r["id"]: r["label"] for r in rows}
    return st.selectbox(label, list(names), format_func=names.get, key=key)


def hostels_page():
    with st.form("hostel"):
        name = st.text_input("Hostel name")
        location = st.text_input("Location")
        if st.form_submit_button("Add hostel"):
            if name.strip() and location.strip():
                execute("INSERT INTO Hostel (Name, Location) VALUES (%s,%s)",
                        (name.strip(), location.strip()), "Hostel added.")
            else:
                st.warning("Fill in all fields.")
    show(fetch("SELECT * FROM Hostel"))


def staff_page():
    with st.form("staff"):
        name = st.text_input("Staff name")
        role = st.text_input("Role")
        phone = st.text_input("Phone", max_chars=15)
        if st.form_submit_button("Add staff"):
            if name.strip() and role.strip() and phone.strip():
                execute("INSERT INTO Staff (Name, Role, Phone) VALUES (%s,%s,%s)",
                        (name.strip(), role.strip(), phone.strip()), "Staff added.")
            else:
                st.warning("Fill in all fields.")
    show(fetch("SELECT * FROM Staff"))


def rooms_page():
    hostels = fetch("SELECT Hostel_ID AS id, Name AS label FROM Hostel")
    staff = fetch("SELECT Staff_ID AS id, CONCAT(Name, ' (', Role, ')') AS label FROM Staff")
    if not hostels or not staff:
        st.warning("Add at least one hostel and one staff member first.")
        return
    with st.form("room"):
        hostel_id = pick("Hostel", hostels, "room_hostel")
        staff_id = pick("Maintained by", staff, "room_staff")
        room_type = st.selectbox("Room type", ["Single", "Double", "Triple", "Dormitory"])
        capacity = st.number_input("Capacity", min_value=1, max_value=20, value=1)
        if st.form_submit_button("Add room"):
            execute("INSERT INTO Room (Room_Type, Hostel_ID, Staff_ID, Capacity) VALUES (%s,%s,%s,%s)",
                    (room_type, hostel_id, staff_id, capacity), "Room added.")
    show(fetch("""
        SELECT r.Room_ID, h.Name AS Hostel, r.Room_Type, r.Capacity,
               r.Capacity - COUNT(a.Allocation_ID) AS Free_Beds, s.Name AS Staff
        FROM Room r
        JOIN Hostel h ON h.Hostel_ID = r.Hostel_ID
        JOIN Staff s ON s.Staff_ID = r.Staff_ID
        LEFT JOIN Allocation a ON a.Room_ID = r.Room_ID AND a.Release_Date IS NULL
        GROUP BY r.Room_ID, h.Name, r.Room_Type, r.Capacity, s.Name
        ORDER BY r.Room_ID
    """))


def students_page():
    with st.form("student"):
        name = st.text_input("Name")
        dept = st.text_input("Department")
        phone = st.text_input("Phone", max_chars=15)
        email = st.text_input("Email")
        year = st.number_input("Year", min_value=1, max_value=5, value=1)
        if st.form_submit_button("Add student"):
            values = [v.strip() for v in (name, dept, phone, email)]
            if all(values):
                execute("INSERT INTO Student (Name, Department, Phone, Email, Year) VALUES (%s,%s,%s,%s,%s)",
                        (*values, year), "Student added.")
            else:
                st.warning("Fill in all fields.")
    search = st.text_input("Search by name")
    show(fetch("SELECT * FROM Student WHERE Name LIKE %s", (f"%{search}%",)))


def allocation_page():
    st.subheader("Allot a room")
    students = fetch("""
        SELECT Student_ID AS id, CONCAT(Student_ID, ' - ', Name) AS label FROM Student
        WHERE Student_ID NOT IN
              (SELECT Student_ID FROM Allocation WHERE Release_Date IS NULL)
    """)
    rooms = fetch("""
        SELECT r.Room_ID AS id,
               CONCAT('Room ', r.Room_ID, ' - ', h.Name, ' (', r.Room_Type, ')') AS label
        FROM Room r JOIN Hostel h ON h.Hostel_ID = r.Hostel_ID
        WHERE r.Capacity > (SELECT COUNT(*) FROM Allocation a
                            WHERE a.Room_ID = r.Room_ID AND a.Release_Date IS NULL)
    """)
    if students and rooms:
        with st.form("allot"):
            student_id = pick("Student", students, "allot_student")
            room_id = pick("Room", rooms, "allot_room")
            allot_date = st.date_input("Allotment date", max_value=date.today())
            if st.form_submit_button("Allot"):
                allot_room(student_id, room_id, allot_date)
    else:
        st.info("You need a student without a room and a room with a free bed.")

    st.subheader("Release a room")
    active = fetch("""
        SELECT a.Allocation_ID AS id, CONCAT(s.Name, ' - Room ', a.Room_ID) AS label
        FROM Allocation a JOIN Student s ON s.Student_ID = a.Student_ID
        WHERE a.Release_Date IS NULL
    """)
    if active:
        with st.form("release"):
            alloc_id = pick("Allocation", active, "release_alloc")
            if st.form_submit_button("Release"):
                execute("UPDATE Allocation SET Release_Date=%s WHERE Allocation_ID=%s AND Release_Date IS NULL",
                        (date.today(), alloc_id), "Room released.")

    st.subheader("Allocation history")
    show(fetch("""
        SELECT a.Allocation_ID, s.Name AS Student, a.Room_ID, h.Name AS Hostel,
               a.Allotment_Date, a.Release_Date
        FROM Allocation a
        JOIN Student s ON s.Student_ID = a.Student_ID
        JOIN Room r ON r.Room_ID = a.Room_ID
        JOIN Hostel h ON h.Hostel_ID = r.Hostel_ID
        ORDER BY a.Allocation_ID DESC
    """))


st.set_page_config(page_title="Hostel Room Allocation", page_icon="🏨")
st.title("🏨 Hostel Room Allocation System")

pages = {
    "Hostels": hostels_page,
    "Staff": staff_page,
    "Rooms": rooms_page,
    "Students": students_page,
    "Allocations": allocation_page,
}
choice = st.sidebar.radio("Menu", list(pages))

try:
    if not fetch("SHOW COLUMNS FROM Room LIKE 'Capacity'"):
        st.error("Add the Capacity column to the Room table first, then refresh.")
        st.stop()
    pages[choice]()
except mysql.connector.Error as e:
    st.error(f"Database error: {e.msg}")