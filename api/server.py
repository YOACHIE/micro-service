from flask import Flask, request, jsonify
from flask_cors import CORS
import psycopg2
from minio import Minio
import os
import time

app = Flask(__name__)
CORS(app)

# =========================
# WAIT DATABASE READY
# =========================
time.sleep(5)

# =========================
# POSTGRES CONNECTION
# =========================
conn = psycopg2.connect(
    host="postgres",
    database=os.getenv("POSTGRES_DB"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD")
)

cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users(
    id SERIAL PRIMARY KEY,
    name TEXT,
    email TEXT,
    photo_url TEXT
)
""")

conn.commit()

# =========================
# MINIO CONNECTION
# =========================
minio_client = Minio(
    "minio:9000",
    access_key=os.getenv("MINIO_ROOT_USER"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
    secure=False
)

bucket = os.getenv("MINIO_BUCKET")

if not minio_client.bucket_exists(bucket):
    minio_client.make_bucket(bucket)

# =========================
# API DOCS
# =========================
@app.route("/docs")
def docs():
    return jsonify({
        "API Documentation": {
            "GET /users": "Get all users",
            "POST /users": "Create user (name,email,photo)",
            "PUT /users/<id>": "Update user name/email",
            "DELETE /users/<id>": "Delete user"
        }
    })

# =========================
# CREATE USER
# =========================
@app.route("/users", methods=["POST"])
def create_user():

    name = request.form.get("name")
    email = request.form.get("email")
    photo = request.files.get("photo")

    if not name or not email or not photo:
        return jsonify({"error":"name, email, photo required"}),400

    filename = photo.filename

    minio_client.put_object(
        bucket,
        filename,
        photo,
        length=-1,
        part_size=10*1024*1024
    )

    photo_url = f"http://localhost:9000/{bucket}/{filename}"

    cur = conn.cursor()

    cur.execute(
        "INSERT INTO users (name,email,photo_url) VALUES (%s,%s,%s)",
        (name,email,photo_url)
    )

    conn.commit()

    cur.close()

    return jsonify({"message":"user created"})


# =========================
# GET USERS
# =========================
@app.route("/users", methods=["GET"])
def get_users():

    cur = conn.cursor()

    cur.execute("SELECT * FROM users")

    rows = cur.fetchall()

    result = []

    for r in rows:
        result.append({
            "id": r[0],
            "name": r[1],
            "email": r[2],
            "photo": r[3]
        })

    cur.close()

    return jsonify(result)

# =========================
# UPDATE USER
# =========================
@app.route("/users/<int:id>", methods=["PUT"])
def update_user(id):

    data = request.json

    name = data.get("name")
    email = data.get("email")

    cur = conn.cursor()

    cur.execute(
        "UPDATE users SET name=%s,email=%s WHERE id=%s",
        (name,email,id)
    )

    conn.commit()

    cur.close()

    return jsonify({"message":"user updated"})

# =========================
# DELETE USER
# =========================
@app.route("/users/<int:id>", methods=["DELETE"])
def delete_user(id):

    cur = conn.cursor()

    cur.execute("DELETE FROM users WHERE id=%s",(id,))

    conn.commit()

    cur.close()

    return jsonify({"message":"user deleted"})


# =========================
# RUN SERVER
# =========================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)