import os
import httpx
from typing import Optional
from models.schemas import StorageRequest, StorageResponse
import uuid


class StorageService:
    """
    Service for storing student interactions and responses
    This is a stub that can be connected to your actual API
    """

    def __init__(self, api_url: Optional[str] = None, api_key: Optional[str] = None):
        # Use provided parameters or fall back to environment variables
        self.api_url = api_url or os.getenv("STORAGE_API_URL", "http://localhost:8001/api/store")
        self.api_key = api_key or os.getenv("STORAGE_API_KEY", "")
        self.timeout = 10.0

    async def save_interaction(self, request: StorageRequest) -> StorageResponse:
        """
        Save a student's interaction (question + response) to external API

        Args:
            request: StorageRequest with interaction data

        Returns:
            StorageResponse with success status
        """

        # Prepare payload
        payload = {
            "session_id": request.session_id,
            "student_id": request.student_id,
            "question_id": request.question_id,
            "question_text": request.question_text,
            "student_answer": request.student_answer,
            "is_correct": request.is_correct,
            "corrections": request.corrections,
            "timestamp": request.timestamp.isoformat()
        }

        headers = {
            "Content-Type": "application/json",
        }

        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    self.api_url,
                    json=payload,
                    headers=headers
                )

                if response.status_code in [200, 201]:
                    data = response.json()
                    return StorageResponse(
                        success=True,
                        message="Interaction saved successfully",
                        interaction_id=data.get("id", str(uuid.uuid4()))
                    )
                else:
                    print(f"Storage API error: {response.status_code} - {response.text}")
                    return StorageResponse(
                        success=False,
                        message=f"API returned status {response.status_code}",
                        interaction_id=None
                    )

        except httpx.RequestError as e:
            print(f"Error connecting to storage API: {e}")
            # For now, just log and continue (stub behavior)
            # In production, you might want to queue for retry
            return StorageResponse(
                success=False,
                message=f"Connection error: {str(e)}",
                interaction_id=None
            )

        except Exception as e:
            print(f"Unexpected error in save_interaction: {e}")
            return StorageResponse(
                success=False,
                message=f"Error: {str(e)}",
                interaction_id=None
            )

    async def save_interaction_local(self, request: StorageRequest) -> StorageResponse:
        """
        Save interaction to local file (fallback/development mode)
        Useful when external API is not available
        """
        try:
            import json
            from pathlib import Path

            # Create logs directory if it doesn't exist
            log_dir = Path("logs")
            log_dir.mkdir(exist_ok=True)

            log_file = log_dir / f"interactions_{request.session_id}.jsonl"

            # Append to JSONL file
            with open(log_file, "a") as f:
                data = {
                    "session_id": request.session_id,
                    "student_id": request.student_id,
                    "question_id": request.question_id,
                    "question_text": request.question_text,
                    "student_answer": request.student_answer,
                    "is_correct": request.is_correct,
                    "corrections": request.corrections,
                    "timestamp": request.timestamp.isoformat()
                }
                f.write(json.dumps(data) + "\n")

            return StorageResponse(
                success=True,
                message="Interaction saved locally",
                interaction_id=str(uuid.uuid4())
            )

        except Exception as e:
            print(f"Error saving interaction locally: {e}")
            return StorageResponse(
                success=False,
                message=f"Error: {str(e)}",
                interaction_id=None
            )

    async def get_student_history(self, student_id: str, limit: int = 10) -> list:
        """
        Retrieve student's interaction history
        This is a stub - implement based on your storage API
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.api_url}/history/{student_id}",
                    params={"limit": limit},
                    headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    print(f"Error retrieving history: {response.status_code}")
                    return []

        except Exception as e:
            print(f"Error in get_student_history: {e}")
            return []
