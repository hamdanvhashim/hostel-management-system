-- Hostel Room Allocation System (based on the ER diagram)
-- Requires MySQL 8.0.16 or later

CREATE DATABASE IF NOT EXISTS hostel_db;
USE hostel_db;

CREATE TABLE Hostel (
    Hostel_ID  INT AUTO_INCREMENT PRIMARY KEY,
    Name       VARCHAR(100) NOT NULL UNIQUE,
    Location   VARCHAR(150) NOT NULL
);

CREATE TABLE Staff (
    Staff_ID   INT AUTO_INCREMENT PRIMARY KEY,
    Name       VARCHAR(100) NOT NULL,
    Role       VARCHAR(50)  NOT NULL,
    Phone      VARCHAR(15)  NOT NULL
);

CREATE TABLE Student (
    Student_ID INT AUTO_INCREMENT PRIMARY KEY,
    Name       VARCHAR(100) NOT NULL,
    Department VARCHAR(100) NOT NULL,
    Phone      VARCHAR(15)  NOT NULL,
    Email      VARCHAR(100) NOT NULL UNIQUE,
    Year       TINYINT      NOT NULL CHECK (Year BETWEEN 1 AND 5)
);

CREATE TABLE Room (
    Room_ID    INT AUTO_INCREMENT PRIMARY KEY,
    Room_Type  ENUM('Single','Double','Triple','Dormitory') NOT NULL,
    Hostel_ID  INT NOT NULL,   -- Belongs_To
    Staff_ID   INT NOT NULL,   -- Maintained_By
    FOREIGN KEY (Hostel_ID) REFERENCES Hostel(Hostel_ID),
    FOREIGN KEY (Staff_ID)  REFERENCES Staff(Staff_ID)
);

CREATE TABLE Allocation (
    Allocation_ID  INT AUTO_INCREMENT PRIMARY KEY,
    Student_ID     INT NOT NULL,   -- Has
    Room_ID        INT NOT NULL,   -- For
    Allotment_Date DATE NOT NULL,
    Release_Date   DATE NULL,      -- NULL means still staying
    -- Allows only one active allocation per student
    Active_Student INT AS (IF(Release_Date IS NULL, Student_ID, NULL)) VIRTUAL,
    UNIQUE (Active_Student),
    CHECK (Release_Date IS NULL OR Release_Date >= Allotment_Date),
    FOREIGN KEY (Student_ID) REFERENCES Student(Student_ID),
    FOREIGN KEY (Room_ID)    REFERENCES Room(Room_ID)
);

