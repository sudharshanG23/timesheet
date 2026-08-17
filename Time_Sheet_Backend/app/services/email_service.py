"""Email notification service for sending email alerts."""
from typing import Optional, List
import asyncio
import logging
from app.config import get_settings
from app.services.outlook_graph_mail_service import outlook_graph_mail_service
 
logger = logging.getLogger(__name__)


class EmailService:
    """Service for sending email notifications."""

    def __init__(self):
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return outlook_graph_mail_service.is_enabled() and outlook_graph_mail_service.is_configured()

    def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """Send an email synchronously."""
        return outlook_graph_mail_service.send_email(
            recipient_email=to_email,
            recipient_name=to_email,
            subject=subject,
            html_body=html_content,
            text_body=text_content,
            template_id="general",
            metadata={"source": "email_service"},
        )

    async def send_email_async(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> bool:
        """Send an email asynchronously."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.send_email(to_email, subject, html_content, text_content)
        )

# Email templates
class EmailTemplates:
    """HTML email templates for various notifications."""
    
    @staticmethod
    def base_template(content: str, title: str) -> str:
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f4f4f5; margin: 0; padding: 20px; }}
                .container {{ max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 24px; text-align: center; }}
                .header h1 {{ margin: 0; font-size: 24px; }}
                .content {{ padding: 24px; }}
                .button {{ display: inline-block; background: #667eea; color: white; padding: 12px 24px; text-decoration: none; border-radius: 8px; margin: 16px 0; }}
                .footer {{ background: #f4f4f5; padding: 16px; text-align: center; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>{title}</h1>
                </div>
                <div class="content">
                    {content}
                </div>
                <div class="footer">
                    <p>This email was sent by TimeSheet App</p>
                    <p>You can manage your notification preferences in your account settings.</p>
                </div>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def task_assigned(task_name: str, assigned_by: str, due_date: str, task_url: str) -> str:
        content = f"""
        <h2>You've been assigned a new task</h2>
        <p><strong>{assigned_by}</strong> has assigned you to:</p>
        <div style="background: #f8f9fa; padding: 16px; border-radius: 8px; border-left: 4px solid #667eea;">
            <h3 style="margin: 0 0 8px 0;">{task_name}</h3>
            <p style="margin: 0; color: #666;">Due: {due_date}</p>
        </div>
        <a href="{task_url}" class="button">View Task</a>
        """
        return EmailTemplates.base_template(content, "New Task Assignment")
    
    @staticmethod
    def deadline_reminder(task_name: str, due_date: str, task_url: str) -> str:
        content = f"""
        <h2>⏰ Deadline Reminder</h2>
        <p>Don't forget! You have an upcoming deadline:</p>
        <div style="background: #fff3cd; padding: 16px; border-radius: 8px; border-left: 4px solid #ffc107;">
            <h3 style="margin: 0 0 8px 0;">{task_name}</h3>
            <p style="margin: 0; color: #856404;"><strong>Due: {due_date}</strong></p>
        </div>
        <a href="{task_url}" class="button">View Task</a>
        """
        return EmailTemplates.base_template(content, "Deadline Reminder")
    
    @staticmethod
    def task_completed(task_name: str, completed_by: str, task_url: str) -> str:
        content = f"""
        <h2>✅ Task Completed</h2>
        <p><strong>{completed_by}</strong> has completed:</p>
        <div style="background: #d4edda; padding: 16px; border-radius: 8px; border-left: 4px solid #28a745;">
            <h3 style="margin: 0;">{task_name}</h3>
        </div>
        <a href="{task_url}" class="button">View Details</a>
        """
        return EmailTemplates.base_template(content, "Task Completed")
    
    @staticmethod
    def daily_digest(user_name: str, tasks_due: List[dict], tasks_overdue: List[dict]) -> str:
        tasks_html = ""
        
        if tasks_overdue:
            tasks_html += "<h3 style='color: #dc3545;'>⚠️ Overdue Tasks</h3><ul>"
            for task in tasks_overdue:
                tasks_html += f"<li><strong>{task['name']}</strong> - Due: {task['due_date']}</li>"
            tasks_html += "</ul>"
        
        if tasks_due:
            tasks_html += "<h3>📅 Due Today</h3><ul>"
            for task in tasks_due:
                tasks_html += f"<li><strong>{task['name']}</strong></li>"
            tasks_html += "</ul>"
        
        if not tasks_html:
            tasks_html = "<p>🎉 You're all caught up! No tasks due today.</p>"
        
        content = f"""
        <h2>Good morning, {user_name}!</h2>
        <p>Here's your daily task summary:</p>
        {tasks_html}
        <a href="{get_settings().frontend_base_url.rstrip('/')}/tasks" class="button">View All Tasks</a>
        """
        return EmailTemplates.base_template(content, "Daily Digest")
    
    @staticmethod
    def weekly_summary(user_name: str, completed: int, created: int, overdue: int) -> str:
        content = f"""
        <h2>Weekly Summary for {user_name}</h2>
        <table style="width: 100%; border-collapse: collapse;">
            <tr>
                <td style="padding: 16px; text-align: center; background: #d4edda; border-radius: 8px;">
                    <h2 style="margin: 0; color: #28a745;">{completed}</h2>
                    <p style="margin: 0; color: #155724;">Completed</p>
                </td>
                <td style="width: 16px;"></td>
                <td style="padding: 16px; text-align: center; background: #cce5ff; border-radius: 8px;">
                    <h2 style="margin: 0; color: #004085;">{created}</h2>
                    <p style="margin: 0; color: #004085;">New Tasks</p>
                </td>
                <td style="width: 16px;"></td>
                <td style="padding: 16px; text-align: center; background: #f8d7da; border-radius: 8px;">
                    <h2 style="margin: 0; color: #721c24;">{overdue}</h2>
                    <p style="margin: 0; color: #721c24;">Overdue</p>
                </td>
            </tr>
        </table>
        <a href="{get_settings().frontend_base_url.rstrip('/')}/dashboard" class="button">View Dashboard</a>
        """
        return EmailTemplates.base_template(content, "Weekly Summary")

    @staticmethod
    def welcome_user(user_name: str, login_url: str, initial_password: str = "", user_email: str = "") -> str:
        password_block = (
            f"""
        <p style="margin-top:16px;">Your temporary login credentials are:</p>
        <table style="border:1px solid #e2e8f0;border-radius:8px;padding:12px 20px;background:#f8fafc;width:auto;margin:12px 0;">
          <tr><td style="padding:4px 12px 4px 0;color:#64748b;font-size:14px;">Email</td>
              <td style="font-weight:600;font-size:14px;">{user_email}</td></tr>
          <tr><td style="padding:4px 12px 4px 0;color:#64748b;font-size:14px;">Password</td>
              <td style="font-weight:600;font-size:14px;font-family:monospace;letter-spacing:1px;">{initial_password}</td></tr>
        </table>
        <p style="color:#ef4444;font-size:13px;">You will be asked to change this password the first time you sign in.</p>
        """
            if initial_password
            else ""
        )
        content = f"""
        <h2>Welcome to TimeSheet App, {user_name}!</h2>
        <p>Your account has been created successfully. You can now log in to manage your tasks and track your time.</p>
        {password_block}
        <p>Use the button below to log in and get started:</p>
        <a href="{login_url}" class="button">Log In Now</a>
        <p>If you have any questions, please contact your administrator.</p>
        """
        return EmailTemplates.base_template(content, "Welcome to TimeSheet App")


# Singleton instance
email_service = EmailService()


# Helper functions
async def send_welcome_email(to_email: str, user_name: str, login_url: str, initial_password: str = ""):
    """Send welcome email to a new user."""
    html = EmailTemplates.welcome_user(user_name, login_url, initial_password, to_email)
    await email_service.send_email_async(
        to_email=to_email,
        subject="Welcome to TimeSheet App",
        html_content=html
    )


async def send_task_assigned_email(
    to_email: str,
    task_name: str,
    assigned_by: str,
    due_date: str,
    task_url: str
):
    """Send task assignment email."""
    html = EmailTemplates.task_assigned(task_name, assigned_by, due_date, task_url)
    await email_service.send_email_async(
        to_email=to_email,
        subject=f"New Task: {task_name}",
        html_content=html
    )


async def send_deadline_reminder_email(
    to_email: str,
    task_name: str,
    due_date: str,
    task_url: str
):
    """Send deadline reminder email."""
    html = EmailTemplates.deadline_reminder(task_name, due_date, task_url)
    await email_service.send_email_async(
        to_email=to_email,
        subject=f"Reminder: {task_name} due {due_date}",
        html_content=html
    )


async def send_daily_digest_email(
    to_email: str,
    user_name: str,
    tasks_due: List[dict],
    tasks_overdue: List[dict]
):
    """Send daily digest email."""
    html = EmailTemplates.daily_digest(user_name, tasks_due, tasks_overdue)
    await email_service.send_email_async(
        to_email=to_email,
        subject="Your Daily Task Digest",
        html_content=html
    )
