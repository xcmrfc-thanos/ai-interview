from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc)


def import_workspace_models():
    """Register personal workspace model metadata before table creation."""
    from .Applicant import Applicant
    from .CopilotEvent import CopilotEvent
    from .CopilotSession import CopilotSession
    from .CopilotTurn import CopilotTurn
    from .InterviewPlan import InterviewPlan
    from .KnowledgeItem import KnowledgeItem
    from .LlmConfig import LlmConfig
    from .MockInterview import MockInterview
    from .MockInterviewTurn import MockInterviewTurn
    from .PreparationPack import PreparationPack
    from .Review import Review
    from .ResumeOptimization import ResumeOptimization
    from .Resume import Resume
    from .User import User
    from .VoiceProfile import VoiceProfile

    return (
        InterviewPlan,
        PreparationPack,
        KnowledgeItem,
        CopilotSession,
        CopilotTurn,
        CopilotEvent,
        MockInterview,
        MockInterviewTurn,
        Review,
        ResumeOptimization,
        User,
        Applicant,
        Resume,
        VoiceProfile,
    )


def import_legacy_models():
    """注册企业端（ATS）遗留模型：接口已归档，但模型与表按 spec 保留（docs/archive/legacy-company/）。"""
    from .AIInterview import AIInterview
    from .Application import Application
    from .Company import Company
    from .InterviewScores import InterviewScores
    from .Job import Job
    from .Report import Report
    from .ResumeScores import ResumeScores

    return (Company, Job, Application, AIInterview, InterviewScores, ResumeScores, Report)
