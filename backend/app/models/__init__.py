"""ORM model registry for SQLAlchemy and Alembic discovery."""

from app.models.activity import ActivityLog
from app.models.category import Category
from app.models.document import SourceDocument, SourceFile
from app.models.material import MaterialBlock
from app.models.ocr import OCRCache, OCRJob
from app.models.suggestion import Suggestion
from app.models.question import (
    ModifiedQuestion,
    ModifiedQuestionReference,
    OriginalQuestion,
    QuestionImage,
    QuestionVersion,
)
from app.models.system import AIUsageLog, ExportDocument, ExportDocumentItem, SystemSetting
from app.models.user import User

__all__ = [
    "ActivityLog",
    "AIUsageLog",
    "Category",
    "ExportDocument",
    "ExportDocumentItem",
    "MaterialBlock",
    "ModifiedQuestion",
    "ModifiedQuestionReference",
    "OCRCache",
    "OCRJob",
    "OriginalQuestion",
    "QuestionImage",
    "QuestionVersion",
    "SourceDocument",
    "SourceFile",
    "Suggestion",
    "SystemSetting",
    "User",
]
