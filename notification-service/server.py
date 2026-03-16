"""
Notification Service - Send notifications (mock)
"""

import grpc
import uuid
import time
import threading
from concurrent import futures
from typing import Dict, Callable

import sys
sys.path.append('../proto')
import notification_pb2
import notification_pb2_grpc


class NotificationStore:
    """Mock notification storage"""

    def __init__(self):
        self.notifications: Dict[str, notification_pb2.NotificationEvent] = {}
        self.lock = threading.Lock()

    def send_notification(self, user_id: str, title: str, message: str,
                         notification_type: str) -> str:
        """Send notification"""
        notification_id = str(uuid.uuid4())[:8]
        notification = notification_pb2.NotificationEvent(
            notification_id=notification_id,
            title=title,
            message=message,
            notification_type=notification_type,
            timestamp=int(time.time() * 1000)
        )
        self.notifications[notification_id] = notification
        return notification_id


class NotificationService(notification_pb2_grpc.NotificationServiceServicer):
    """gRPC Notification Service (Mock)"""

    def __init__(self):
        self.store = NotificationStore()
        self.subscribers: Dict[str, list] = {}  # user_id -> [callbacks]

    def SendNotification(self, request: notification_pb2.NotificationRequest,
                         context: grpc.ServicerContext) -> notification_pb2.NotificationResponse:
        """Send single notification"""
        notification_id = self.store.send_notification(
            request.user_id,
            request.title,
            request.message,
            request.notification_type
        )
        print(f"[NOTIFICATION] {request.notification_type.upper()} to {request.user_id}: {request.title}")

        return notification_pb2.NotificationResponse(
            success=True,
            notification_id=notification_id,
            message="Notification sent"
        )

    def StreamNotifications(self, request: notification_pb2.StreamNotificationsRequest,
                            context: grpc.ServicerContext):
        """Stream notifications to user (mock - just yield one welcome message)"""
        user_id = request.user_id

        # Send welcome message
        yield notification_pb2.NotificationEvent(
            notification_id="welcome",
            title="Welcome!",
            message="You are now subscribed to notifications",
            notification_type="system",
            timestamp=int(time.time() * 1000)
        )

        # Keep stream alive
        while context.is_active():
            time.sleep(5)
            # In real system, would push notifications as they arrive


def serve(port: int = 50103):
    """Start Notification Service"""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    notification_pb2_grpc.add_NotificationServiceServicer_to_server(NotificationService(), server)
    server.add_insecure_port(f'[::]:{port}')
    server.start()
    print(f"Notification Service started on port {port}")
    server.wait_for_termination()


if __name__ == '__main__':
    serve()
