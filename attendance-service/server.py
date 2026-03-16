"""
Attendance Service - Track employee attendance
"""

import grpc
import uuid
import time
import threading
from datetime import datetime
from concurrent import futures
from typing import Dict, Optional

import sys
sys.path.append('../proto')
import attendance_pb2
import attendance_pb2_grpc
import auth_pb2
import auth_pb2_grpc


class AttendanceStore:
    """In-memory attendance storage"""

    def __init__(self):
        self.records: Dict[str, attendance_pb2.AttendanceRecord] = {}
        self.lock = threading.Lock()

    def create_record(self, user_id: str, username: str) -> attendance_pb2.AttendanceRecord:
        """Create clock-in record"""
        today = int(datetime.now().strftime('%Y%m%d'))
        now = int(time.time() * 1000)

        # Check if already clocked in today
        existing = self.get_active_record(user_id, today)
        if existing:
            return existing

        record_id = str(uuid.uuid4())[:8]
        # Check if late (after 9 AM)
        current_hour = datetime.now().hour
        status = "late" if current_hour >= 9 else "present"

        record = attendance_pb2.AttendanceRecord(
            id=record_id,
            user_id=user_id,
            username=username,
            clock_in=now,
            clock_out=0,
            status=status,
            date=today
        )
        self.records[record_id] = record
        return record

    def clock_out(self, record_id: str) -> Optional[attendance_pb2.AttendanceRecord]:
        """Update record with clock-out time"""
        with self.lock:
            if record_id in self.records:
                record = self.records[record_id]
                record.clock_out = int(time.time() * 1000)
                return record
        return None

    def get_active_record(self, user_id: str, date: int) -> Optional[attendance_pb2.AttendanceRecord]:
        """Get active (not clocked out) record for user on date"""
        with self.lock:
            for record in self.records.values():
                if record.user_id == user_id and record.date == date and record.clock_out == 0:
                    return record
        return None

    def get_record(self, record_id: str) -> Optional[attendance_pb2.AttendanceRecord]:
        """Get record by ID"""
        return self.records.get(record_id)

    def get_user_records(self, user_id: str, start_date: int = 0, end_date: int = 0) -> list:
        """Get all records for user"""
        with self.lock:
            records = [r for r in self.records.values() if r.user_id == user_id]
            if start_date:
                records = [r for r in records if r.date >= start_date]
            if end_date:
                records = [r for r in records if r.date <= end_date]
            return records


class AttendanceService(attendance_pb2_grpc.AttendanceServiceServicer):
    """gRPC Attendance Service"""

    def __init__(self, auth_channel: grpc.Channel):
        self.auth_stub = auth_pb2_grpc.AuthServiceStub(auth_channel)
        self.store = AttendanceStore()
        self.subscribers: Dict[str, list] = {}  # token -> list of stream generators
        self.lock = threading.Lock()

    def _validate_token(self, token: str) -> tuple:
        """Validate token via Auth Service"""
        try:
            response = self.auth_stub.ValidateToken(auth_pb2.ValidateTokenRequest(token=token))
            return response.valid, response.user_id, response.role, response.message
        except grpc.RpcError:
            return False, None, None, "Auth service unavailable"

    def _notify_subscribers(self, event: attendance_pb2.AttendanceEvent):
        """Notify all subscribers of attendance event"""
        with self.lock:
            for streams in self.subscribers.values():
                for stream in streams:
                    try:
                        stream.append(event)
                    except:
                        pass

    def ClockIn(self, request: attendance_pb2.ClockInRequest,
                context: grpc.ServicerContext) -> attendance_pb2.ClockInResponse:
        """Clock in"""
        valid, user_id, role, message = self._validate_token(request.token)
        if not valid:
            return attendance_pb2.ClockInResponse(
                success=False,
                message=f"Authentication failed: {message}"
            )

        record = self.store.create_record(user_id, "User")  # Would fetch username from auth

        return attendance_pb2.ClockInResponse(
            success=True,
            message=f"Clocked in at {datetime.now().strftime('%H:%M:%S')}",
            record=record
        )

    def ClockOut(self, request: attendance_pb2.ClockOutRequest,
                 context: grpc.ServicerContext) -> attendance_pb2.ClockOutResponse:
        """Clock out"""
        valid, user_id, role, message = self._validate_token(request.token)
        if not valid:
            return attendance_pb2.ClockOutResponse(
                success=False,
                message=f"Authentication failed: {message}"
            )

        today = int(datetime.now().strftime('%Y%m%d'))
        active = self.store.get_active_record(user_id, today)

        if not active:
            return attendance_pb2.ClockOutResponse(
                success=False,
                message="No active clock-in record found"
            )

        record = self.store.clock_out(active.id)

        return attendance_pb2.ClockOutResponse(
            success=True,
            message=f"Clocked out at {datetime.now().strftime('%H:%M:%S')}",
            record=record
        )

    def GetAttendance(self, request: attendance_pb2.GetAttendanceRequest,
                      context: grpc.ServicerContext) -> attendance_pb2.GetAttendanceResponse:
        """Get single attendance record"""
        record = self.store.get_record(request.record_id)
        if record:
            return attendance_pb2.GetAttendanceResponse(
                success=True,
                record=record
            )
        return attendance_pb2.GetAttendanceResponse(
            success=False,
            message="Record not found"
        )

    def GetUserAttendance(self, request: attendance_pb2.GetUserAttendanceRequest,
                          context: grpc.ServicerContext) -> attendance_pb2.GetUserAttendanceResponse:
        """Get all attendance records for user"""
        valid, user_id, role, message = self._validate_token(request.token)
        if not valid:
            return attendance_pb2.GetUserAttendanceResponse(
                success=False,
                message=f"Authentication failed: {message}"
            )

        records = self.store.get_user_records(
            user_id,
            request.start_date if request.start_date else 0,
            request.end_date if request.end_date else 0
        )

        return attendance_pb2.GetUserAttendanceResponse(
            success=True,
            records=records
        )

    def StreamAttendance(self, request: attendance_pb2.StreamAttendanceRequest,
                         context: grpc.ServicerContext):
        """Server streaming for real-time attendance updates"""
        valid, user_id, role, message = self._validate_token(request.token)
        if not valid:
            context.set_code(grpc.StatusCode.UNAUTHENTICATED)
            context.set_details(message)
            return

        # Simple stream - yield current status
        today = int(datetime.now().strftime('%Y%m%d'))
        active = self.store.get_active_record(user_id, today)

        if active:
            yield attendance_pb2.AttendanceEvent(
                event_type="clock_in",
                record=active,
                timestamp=int(time.time() * 1000)
            )


def serve(port: int = 50102):
    """Start Attendance Service"""
    auth_channel = grpc.insecure_channel('localhost:50101')

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    attendance_pb2_grpc.add_AttendanceServiceServicer_to_server(
        AttendanceService(auth_channel), server
    )
    server.add_insecure_port(f'[::]:{port}')
    server.start()
    print(f"Attendance Service started on port {port}")
    server.wait_for_termination()


if __name__ == '__main__':
    serve()
