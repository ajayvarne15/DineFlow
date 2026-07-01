CREATE DATABASE restaurant_db;

USE restaurant_db;

CREATE TABLE users(

id INT AUTO_INCREMENT PRIMARY KEY,

username VARCHAR(100),

password VARCHAR(255),

role VARCHAR(20)

);

INSERT INTO users(username,password,role)

VALUES

('admin',

'admin123',

'admin');