"""File upload service for handling receipt uploads."""
import os
import uuid
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple
from fastapi import UploadFile, HTTPException
import logging

logger = logging.getLogger(__name__)


# Configure upload directories
UPLOAD_DIR = Path("uploads/receipts")
HELP_ARTICLE_UPLOAD_DIR = Path("uploads/help-articles")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".pdf", ".webp"}
HELP_ARTICLE_ALLOWED_EXTENSIONS = {
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".zip",
}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
HELP_ARTICLE_MAX_FILE_SIZE = 25 * 1024 * 1024  # 25MB


def ensure_upload_dir():
    """Ensure upload directory exists."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def ensure_help_article_upload_dir():
    """Ensure help article upload directory exists."""
    HELP_ARTICLE_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def validate_file(file: UploadFile) -> Tuple[bool, str]:
    """Validate uploaded file."""
    if not file.filename:
        return False, "No filename provided"
    
    # Check extension
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
    
    return True, ""


async def save_receipt(
    file: UploadFile,
    expense_id: str,
    item_id: Optional[str] = None
) -> str:
    """
    Save uploaded receipt file and return the file path.
    
    Args:
        file: The uploaded file
        expense_id: ID of the expense
        item_id: Optional ID of the expense item
        
    Returns:
        The relative path to the saved file
    """
    ensure_upload_dir()
    
    # Validate file
    is_valid, error = validate_file(file)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    
    # Generate unique filename
    ext = Path(file.filename).suffix.lower()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    
    if item_id:
        filename = f"{expense_id}_{item_id}_{timestamp}_{unique_id}{ext}"
    else:
        filename = f"{expense_id}_{timestamp}_{unique_id}{ext}"
    
    # Create expense-specific subdirectory
    expense_dir = UPLOAD_DIR / expense_id
    expense_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = expense_dir / filename
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            content = await file.read()
            
            # Check file size
            if len(content) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=400, 
                    detail=f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)}MB"
                )
            
            buffer.write(content)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save receipt file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save file")
    
    # Return relative path
    return str(file_path.relative_to(UPLOAD_DIR.parent))


def validate_help_article_file(file: UploadFile) -> Tuple[bool, str]:
    """Validate a help article attachment."""
    if not file.filename:
        return False, "No filename provided"

    ext = Path(file.filename).suffix.lower()
    if ext not in HELP_ARTICLE_ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(HELP_ARTICLE_ALLOWED_EXTENSIONS))
        return False, f"Invalid file type. Allowed: {allowed}"

    return True, ""


async def save_help_article_file(file: UploadFile) -> Tuple[str, str, int]:
    """
    Save a help article attachment.

    Returns:
        Public URL path, stored filename, and file size in bytes.
    """
    ensure_help_article_upload_dir()

    is_valid, error = validate_help_article_file(file)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)

    ext = Path(file.filename or "").suffix.lower()
    safe_stem = Path(file.filename or "attachment").stem
    safe_stem = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in safe_stem).strip("-")
    safe_stem = safe_stem[:80] or "attachment"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    stored_filename = f"{safe_stem}_{timestamp}_{unique_id}{ext}"
    file_path = HELP_ARTICLE_UPLOAD_DIR / stored_filename

    try:
        content = await file.read()
        file_size = len(content)
        if file_size > HELP_ARTICLE_MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {HELP_ARTICLE_MAX_FILE_SIZE // (1024 * 1024)}MB",
            )

        with open(file_path, "wb") as buffer:
            buffer.write(content)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save help article attachment: {e}")
        raise HTTPException(status_code=500, detail="Failed to save file")

    # Use the authenticated API alias so downloads keep working through the
    # frontend proxy and Next.js auth header injection.
    return f"/api/uploads/help-articles/{stored_filename}", stored_filename, file_size


def delete_receipt(file_path: str) -> bool:
    """Delete a receipt file."""
    try:
        full_path = Path(file_path)
        if full_path.exists():
            full_path.unlink()
            return True
        return False
    except Exception:
        return False


def get_receipt_url(file_path: str, base_url: str = "/api/uploads") -> str:
    """Get the URL for accessing a receipt file."""
    return f"{base_url}/{file_path}"
