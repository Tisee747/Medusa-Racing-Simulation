from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
import mysql.connector
import os
from datetime import datetime

app = FastAPI()

DB_CONFIG = {
    'host': os.getenv('MEDUSA_DB_HOST', 'localhost'),
    'user': os.getenv('MEDUSA_DB_USER', 'tisee'),
    'password': os.environ['MEDUSA_DB_PASSWORD'],
    'database': os.getenv('MEDUSA_DB_NAME', 'medusa_racegame')
}
TOTAL_LAP = 3

# --- MODEL DATA ---
class RacingStats(BaseModel):
    uuid: str
    avatar_name: str
    checkpoint_id: str
    session_id: str
    time: str = None

class VehicleRegistration(BaseModel):
    uuid: str
    avatar_name: str
    vehicle_name: str

# --- ENDPOINT 1: REGISTRASI KENDARAAN (SISTEM RENTAL) ---
@app.post("/api/register-vehicle")
async def register_vehicle(data: VehicleRegistration):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM vehicle_registration WHERE vehicle_name = %s", (data.vehicle_name,))
        existing_car = cursor.fetchone()

        if existing_car:
            sql = "UPDATE vehicle_registration SET avatar_name = %s, uuid = %s WHERE vehicle_name = %s"
            val = (data.avatar_name, data.uuid, data.vehicle_name)
        else:
            sql = """INSERT INTO vehicle_registration (uuid, avatar_name, vehicle_name)
                     VALUES (%s, %s, %s)"""
            val = (data.uuid, data.avatar_name, data.vehicle_name)

        cursor.execute(sql, val)
        conn.commit()
        return {"status": "success", "message": f"Mobil {data.vehicle_name} didaftarkan untuk {data.avatar_name}"}
    except Exception as e:
        print(f"!!! ERROR REGISTRASI: {e} !!!", flush=True)
        return {"status": "error", "message": "Gagal mendaftarkan kendaraan"}
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()

# --- ENDPOINT 2: STATISTIK BALAPAN ---
@app.post("/api/racing-stats")
async def racing_stats(data: RacingStats):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM racing_stats WHERE session_id = %s AND uuid = %s AND checkpoint_id = 'CP_Finish'", (data.session_id, data.uuid))
        finish_count = cursor.fetchone()[0]
        current_lap = finish_count + 1

        if current_lap > TOTAL_LAP:
             return {"status": "ignored", "message": "Pemain sudah tamat"}

        if data.checkpoint_id == 'CP_01':
            cursor.execute("DELETE FROM racing_stats WHERE session_id = %s AND uuid = %s AND lap = %s", (data.session_id, data.uuid, current_lap))
        else:
            cursor.execute("DELETE FROM racing_stats WHERE session_id = %s AND uuid = %s AND checkpoint_id = %s AND lap = %s", (data.session_id, data.uuid, data.checkpoint_id, current_lap))

        sql = """INSERT INTO racing_stats (uuid, avatar_name, checkpoint_id, session_id, lap)
                 VALUES (%s, %s, %s, %s, %s)"""
        val = (data.uuid, data.avatar_name, data.checkpoint_id, data.session_id, current_lap)

        cursor.execute(sql, val)
        conn.commit()
        return {"status": "success", "lap": current_lap, "message": "Data checkpoint tersimpan"}
    except Exception as e:
        print(f"!!! ERROR DATABASE DARI MARIADB: {e} !!!", flush=True)
        return {"status": "error", "message": "Gagal menyimpan data"}
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()

# --- ENDPOINT 3: LEADERBOARD ---
@app.get("/api/leaderboard/{session_id}")
async def get_leaderboard(session_id: str):
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()

        TRACK_ORDER = ["CP_01", "CP_02", "CP_03", "CP_Finish"]

        sql = """
            SELECT vr.avatar_name, r.lap, r.checkpoint_id, r.time_logged 
            FROM racing_stats r
            JOIN vehicle_registration vr ON r.avatar_name = vr.vehicle_name
            INNER JOIN (
                SELECT uuid, MAX(lap) as max_lap
                FROM racing_stats
                WHERE session_id = %s
                GROUP BY uuid
            ) m ON r.uuid = m.uuid AND r.lap = m.max_lap
            WHERE r.session_id = %s
            ORDER BY r.time_logged ASC
        """
        cursor.execute(sql, (session_id, session_id))
        records = cursor.fetchall()

        if not records:
            return {"data": {}}

        player_stamps = {}
        for row in records:
            nama_asli_driver = row[0]
            lap_tertinggi = row[1]
            cp_id = row[2]
            waktu_mentah = row[3]

            if nama_asli_driver not in player_stamps:
                player_stamps[nama_asli_driver] = {"lap": lap_tertinggi, "cps": {}}

            if cp_id not in player_stamps[nama_asli_driver]["cps"]:
                player_stamps[nama_asli_driver]["cps"][cp_id] = waktu_mentah

        final_players = []
        for player, info in player_stamps.items():
            current_lap = info["lap"]
            stamps = info["cps"]
            
            progress_index = -1
            last_valid_cp = "Belum Start"
            last_valid_time = None

            for i, expected_cp in enumerate(TRACK_ORDER):
                if expected_cp in stamps:
                    progress_index = i
                    last_valid_cp = expected_cp
                    last_valid_time = stamps[expected_cp]
                else:
                    break

            if progress_index > -1:
                waktu_bersih = str(last_valid_time).split()[1] if len(str(last_valid_time).split()) > 1 else str(last_valid_time)
                final_players.append({
                    "nama": player,
                    "lap": current_lap,
                    "progress_index": progress_index,
                    "cp_id": last_valid_cp,
                    "waktu": waktu_bersih,
                    "waktu_sort": last_valid_time
                })

        sorted_players = sorted(
            final_players,
            key=lambda x: (-x["lap"], -x["progress_index"], x["waktu_sort"])
        )

        json_output = {}
        for i, data in enumerate(sorted_players):
            json_output[str(i)] = {
                "rank": str(i + 1),
                "nama": data["nama"],
                "lap": f"L{data['lap']}",
                "cp": data["cp_id"],
                "waktu": data["waktu"]
            }

        return {"data": json_output}
    except Exception as e:
        print(f"!!! ERROR LEADERBOARD: {e} !!!", flush=True)
        return {"data": {}}
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()