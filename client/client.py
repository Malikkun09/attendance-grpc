"""
Attendance System Client - Demo flow
"""

import grpc
import time

import sys
sys.path.append('../proto')
import auth_pb2
import auth_pb2_grpc
import attendance_pb2
import attendance_pb2_grpc


class AttendanceClient:
    """Test client for attendance system"""

    def __init__(self):
        self.auth_channel = grpc.insecure_channel('localhost:50101')
        self.attendance_channel = grpc.insecure_channel('localhost:50102')

        self.auth_stub = auth_pb2_grpc.AuthServiceStub(self.auth_channel)
        self.attendance_stub = attendance_pb2_grpc.AttendanceServiceStub(self.attendance_channel)

        self.token = None
        self.user_id = None

    def login(self, username: str, password: str):
        """Login and get token"""
        response = self.auth_stub.Login(auth_pb2.LoginRequest(
            username=username,
            password=password
        ))
        if response.success:
            self.token = response.token.access_token
            self.user_id = response.user.id
            print(f"Logged in as {username} (ID: {self.user_id})")
            return True
        print(f"Login failed: {response.message}")
        return False

    def clock_in(self):
        """Clock in"""
        response = self.attendance_stub.ClockIn(attendance_pb2.ClockInRequest(token=self.token))
        if response.success:
            print(f"Clocked in at {response.record.clock_in}")
        else:
            print(f"Clock in failed: {response.message}")

    def clock_out(self):
        """Clock out"""
        response = self.attendance_stub.ClockOut(attendance_pb2.ClockOutRequest(token=self.token))
        if response.success:
            print(f"Clocked out. Status: {response.record.status}")
        else:
            print(f"Clock out failed: {response.message}")

    def get_attendance(self):
        """Get today's attendance"""
        response = self.attendance_stub.GetUserAttendance(attendance_pb2.GetUserAttendanceRequest(
            token=self.token
        ))
        print(f"Records: {len(response.records)}")
        for r in response.records:
            print(f"  {r.date}: {r.status}")


def main():
    """Demo attendance flow"""
    print("=== Attendance System Demo ===\n")

    client = AttendanceClient()

    # Login
    print("1. Logging in...")
    if not client.login("alice", "password123"):
        return

    # Clock in
    print("\n2. Clocking in...")
    client.clock_in()

    # Get attendance
    print("\n3. Checking attendance records...")
    client.get_attendance()

    # Clock out (simulate after some time)
    print("\n4. Clocking out...")
    client.clock_out()

    print("\n=== Demo Complete ===")


if __name__ == '__main__':
    main()
