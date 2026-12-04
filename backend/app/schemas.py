from datetime import date, datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2)
    password: str = Field(..., min_length=3)
    portal_role: Optional[str] = None  # admin, teacher, student, parent


class ForgotPasswordRequest(BaseModel):
    identifier: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)


class ClassCreate(BaseModel):
    grade_level: int = Field(..., ge=1, le=10)
    name: str
    section: str = "A"
    capacity: int = 40
    tuition_fee: float = 12000.0


class SubjectCreate(BaseModel):
    name: str
    code: str
    description: Optional[str] = None


class ClassSubjectAssign(BaseModel):
    class_id: int
    subject_ids: List[int]


class StudentCreate(BaseModel):
    student_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    class_id: int
    section: str = "A"
    address: Optional[str] = None
    student_phone: Optional[str] = None
    parent_name: str
    parent_phone: str
    parent_email: Optional[str] = None
    admission_date: Optional[date] = None
    total_fees: Optional[float] = None
    assigned_teacher_id: Optional[int] = None
    student_password: Optional[str] = None
    parent_username: Optional[str] = None
    parent_password: Optional[str] = None


class StudentUpdate(BaseModel):
    student_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    class_id: Optional[int] = None
    section: Optional[str] = None
    address: Optional[str] = None
    student_phone: Optional[str] = None
    parent_name: Optional[str] = None
    parent_phone: Optional[str] = None
    assigned_teacher_id: Optional[int] = None
    total_fees: Optional[float] = None
    is_active: Optional[bool] = None


class TeacherCreate(BaseModel):
    teacher_name: str
    username: str
    password: Optional[str] = None
    email: Optional[str] = None
    phone: str
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    address: Optional[str] = None
    joining_date: Optional[date] = None


class TeacherUpdate(BaseModel):
    teacher_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    address: Optional[str] = None
    is_active: Optional[bool] = None


class TeacherAssignmentCreate(BaseModel):
    teacher_id: int
    class_id: int
    subject_id: int
    is_class_teacher: bool = False


class TeacherAttendanceEntry(BaseModel):
    teacher_id: int
    attendance_date: date
    status: str  # PRESENT, ABSENT, LEAVE
    remarks: Optional[str] = None


class AttendanceItem(BaseModel):
    student_id: int
    status: str  # PRESENT or ABSENT
    remarks: Optional[str] = None


class AttendanceBulkCreate(BaseModel):
    class_id: Optional[int] = None
    attendance_date: date
    entries: List[AttendanceItem]


class PaymentCreate(BaseModel):
    student_id: int
    amount: float = Field(..., gt=0)
    payment_date: Optional[date] = None
    payment_mode: str  # CASH, UPI, BANK_TRANSFER, OTHER
    reference_number: Optional[str] = None
    idempotency_key: Optional[str] = None
    remarks: Optional[str] = None


class FeeUpdate(BaseModel):
    total_fees: float = Field(..., ge=0)
    due_date: Optional[date] = None
    notes: Optional[str] = None


class ExamSubjectItem(BaseModel):
    subject_id: int
    exam_date: date
    start_time: str = "10:00 AM"
    duration_minutes: int = 90
    max_marks: float = 100
    passing_marks: float = 35


class ExaminationCreate(BaseModel):
    name: str
    class_id: int
    exam_type: str = "UNIT_TEST"
    start_date: date
    end_date: date
    is_timetable_published: bool = True
    instructions: Optional[str] = None
    subjects: List[ExamSubjectItem] = []


class ExaminationUpdate(BaseModel):
    name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = None
    is_timetable_published: Optional[bool] = None
    instructions: Optional[str] = None
    subjects: Optional[List[ExamSubjectItem]] = None


class MarkEntryItem(BaseModel):
    student_id: int
    marks_obtained: float = Field(..., ge=0)
    remarks: Optional[str] = None


class MarksBulkEntry(BaseModel):
    examination_id: int
    examination_subject_id: int
    submit_for_approval: bool = True
    notes: Optional[str] = None
    entries: List[MarkEntryItem]


class TeacherDirectMarksEntry(BaseModel):
    exam_name: str = Field(..., min_length=2)
    class_id: int
    subject_id: int
    exam_date: Optional[date] = None
    max_marks: float = Field(100, gt=0)
    exam_type: str = "RE_EXAMINATION"
    submit_for_approval: bool = True
    notes: Optional[str] = None
    entries: List[MarkEntryItem]


class ResultApprovalAction(BaseModel):
    action: str  # APPROVE or REJECT
    rejection_reason: Optional[str] = None
    send_notifications: bool = True


class PublishAllResultsRequest(BaseModel):
    examination_id: Optional[int] = None
    send_notifications: bool = True


class PublicResultLookupRequest(BaseModel):
    mode: str = "register_no"  # register_no | otp
    register_no: Optional[str] = None
    phone: Optional[str] = None
    otp_code: Optional[str] = None
    examination_id: Optional[int] = None
    captcha_token: str
    captcha_answer: str


class PublicResultOtpRequest(BaseModel):
    phone: str = Field(..., min_length=8)


class AiAssistantRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    history: List[dict] = []
    language: str = "auto"


class QuestionOptionInput(BaseModel):
    option_label: str
    option_text: str
    is_correct: bool = False


class QuestionInput(BaseModel):
    question_type: str
    question_text: str
    marks: float = Field(..., gt=0)
    order_index: int = 1
    correct_answer: Optional[str] = None
    match_pairs: Optional[List[dict]] = None
    diagram_spec: Optional[dict] = None
    explanation: Optional[str] = None
    options: List[QuestionOptionInput] = []


class QuestionPaperCreate(BaseModel):
    title: str
    class_id: int
    subject_id: int
    examination_id: Optional[int] = None
    duration_minutes: int = 60
    total_marks: float = Field(..., gt=0)
    evaluation_scheme: Optional[str] = None
    instructions: Optional[str] = None
    watermark_text: Optional[str] = None
    is_online_test: bool = True
    is_published: bool = True
    auto_evaluate_mcq: bool = True
    allow_result_view: bool = True
    quiz_link_enabled: bool = True
    qpds_auto_send: bool = True
    qpds_unlock_at: Optional[datetime] = None
    source_mode: str = "MANUAL"
    uploaded_pdf_name: Optional[str] = None
    uploaded_pdf_data: Optional[str] = None
    questions: List[QuestionInput] = []


class QuestionPaperParseTextRequest(BaseModel):
    raw_text: str = Field(..., min_length=5)
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    title: Optional[str] = None
    duration_minutes: int = 60
    watermark_text: Optional[str] = None


class ManualSchemeItem(BaseModel):
    question_id: Optional[int] = None
    order_index: Optional[int] = None
    correct_answer: Optional[str] = None
    explanation: Optional[str] = None


class ManualSchemeUpdateRequest(BaseModel):
    evaluation_scheme: Optional[str] = None
    items: List[ManualSchemeItem] = []


class ChatMessageCreate(BaseModel):
    message: str = Field("", max_length=2000)
    quiz_paper_id: Optional[int] = None
    attachment_name: Optional[str] = None
    attachment_mime: Optional[str] = None
    attachment_data: Optional[str] = None


class QuestionPaperAdminApproveRequest(BaseModel):
    regenerate_pin: bool = False
    send_notifications: bool = True
    staff_phone: Optional[str] = None
    remarks: Optional[str] = None


class QpdsDispatchRequest(BaseModel):
    unlock_at: Optional[datetime] = None
    clear_schedule: bool = False
    send_to_staff: bool = True
    send_to_all_partners: bool = True
    send_to_group: bool = True
    regenerate_pins: bool = False


class PartnerAccountCreate(BaseModel):
    college_name: str
    username: str
    phone: str
    email: Optional[str] = None
    password: Optional[str] = None


class AdminPartnerDispatchRequest(BaseModel):
    partner_user_id: int
    regenerate_pin: bool = False
    send_notifications: bool = True
    remarks: Optional[str] = None


class TestAnswerSubmit(BaseModel):
    question_id: int
    selected_option_id: Optional[int] = None
    answer_text: Optional[str] = None


class TestAttemptSubmit(BaseModel):
    answers: List[TestAnswerSubmit]


class SubjectiveEvalItem(BaseModel):
    answer_id: int
    marks_awarded: float = Field(..., ge=0)
    teacher_comment: Optional[str] = None


class AttemptEvaluationInput(BaseModel):
    evaluations: List[SubjectiveEvalItem]
    teacher_feedback: Optional[str] = None


class AnnouncementCreate(BaseModel):
    title: str
    category: str
    content: str
    image_path: Optional[str] = None
    event_date: Optional[date] = None
    target_audience: str = "PUBLIC"
    is_published: bool = True
    is_featured: bool = False
    reference_number: Optional[str] = None
    is_official_circular: bool = True
    send_pdf_notifications: bool = False
    class_id: Optional[int] = None


class OfficialCircularSendRequest(BaseModel):
    channel: str = "WHATSAPP"  # WHATSAPP | SMS | BOTH
    class_id: Optional[int] = None
    custom_note: Optional[str] = None


class NotificationDispatchRequest(BaseModel):
    notification_type: str
    channel: str  # SMS, WHATSAPP, BOTH
    student_ids: Optional[List[int]] = None
    class_id: Optional[int] = None
    message: str


class ParentConsentUpdate(BaseModel):
    sms_consent: bool
    whatsapp_consent: bool


class SettingsUpdate(BaseModel):
    tuition_name: Optional[str] = None
    tagline: Optional[str] = None
    director_name: Optional[str] = None
    director_designation: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    academic_year_label: Optional[str] = None
    grading_rules: Optional[List[dict]] = None
    attendance_min_percentage: Optional[float] = None
    exam_settings: Optional[dict] = None
    sms_provider: Optional[str] = None
    sms_enabled: Optional[bool] = None
    msg91_auth_key: Optional[str] = None
    msg91_sender_id: Optional[str] = None
    msg91_template_id: Optional[str] = None
    whatsapp_enabled: Optional[bool] = None
    whatsapp_phone_number_id: Optional[str] = None
    whatsapp_access_token: Optional[str] = None
    whatsapp_webhook_url: Optional[str] = None
    whatsapp_group_id: Optional[str] = None
    sms_webhook_url: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    auto_notify_group_on_events: Optional[bool] = None
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    notification_templates: Optional[dict] = None


class ContactInquiryRequest(BaseModel):
    name: str
    student_name: Optional[str] = None
    phone: str
    email: Optional[str] = None
    student_class: Optional[str] = None
    message: str


class CredentialsPdfRequest(BaseModel):
    scope: str = "students_parents"  # students_parents | students_only | parents_only | teachers | staff_partners | all
    class_id: Optional[int] = None
    teacher_id: Optional[int] = None
    reset_passwords: bool = True
    note: Optional[str] = None


class TeacherOtpRequest(BaseModel):
    phone: str = Field(..., min_length=8)


class TeacherOtpVerify(BaseModel):
    phone: str = Field(..., min_length=8)
    otp_code: str = Field(..., min_length=4, max_length=10)


class ParentPhoneLoginRequest(BaseModel):
    phone: str = Field(..., min_length=8)


class TeacherStudentCreate(BaseModel):
    student_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    class_id: int
    section: str = "A"
    address: Optional[str] = None
    student_phone: Optional[str] = None
    parent_name: Optional[str] = None
    parent_phone: Optional[str] = None
    parent_email: Optional[str] = None
    student_password: Optional[str] = None
    parent_password: Optional[str] = None


class StudentSignupRequest(BaseModel):
    student_name: str = Field(..., min_length=2)
    class_id: int
    student_phone: str = Field(..., min_length=8)
    parent_name: Optional[str] = None
    parent_phone: Optional[str] = None


class AllSubjectsColumnConfig(BaseModel):
    subject_id: int
    max_marks: float = Field(100, gt=0)


class AllSubjectsStudentRow(BaseModel):
    student_id: int
    scores: dict[int, float] = {}
    remarks: Optional[str] = None


class TeacherAllSubjectsMarksEntry(BaseModel):
    examination_id: Optional[int] = None
    exam_name: Optional[str] = None
    exam_type: str = "UNIT_TEST"
    class_id: int
    exam_date: Optional[date] = None
    submit_for_approval: bool = True
    notes: Optional[str] = None
    subjects: List[AllSubjectsColumnConfig]
    entries: List[AllSubjectsStudentRow]


class GatewayTestRequest(BaseModel):
    test_phone: Optional[str] = None
    test_message: Optional[str] = None


class TeacherFeeCollectRequest(BaseModel):
    student_id: int
    total_fees: Optional[float] = Field(None, ge=0)
    amount: float = Field(..., gt=0)
    payment_mode: str = "CASH"
    payment_date: Optional[date] = None
    reference_number: Optional[str] = None
    remarks: Optional[str] = None
    idempotency_key: Optional[str] = None


class AdminFeeReviewRequest(BaseModel):
    action: str  # APPROVE or REJECT
    rejection_reason: Optional[str] = None
    send_notifications: bool = True


class TeacherBankDetailsUpdate(BaseModel):
    bank_account_holder: str = Field(..., min_length=2)
    bank_name: str = Field(..., min_length=2)
    bank_account_number: str = Field(..., min_length=5)
    bank_ifsc: str = Field(..., min_length=4)
    upi_id: Optional[str] = None


class TeacherSalaryRequestCreate(BaseModel):
    month_label: str = Field(..., min_length=3)
    requested_amount: float = Field(..., gt=0)
    remarks: Optional[str] = None


class AdminSalaryPayRequest(BaseModel):
    teacher_id: int
    payout_id: Optional[int] = None
    month_label: str = Field(..., min_length=3)
    base_salary: float = Field(..., ge=0)
    bonus: float = Field(0, ge=0)
    deductions: float = Field(0, ge=0)
    payment_mode: str = "BANK_TRANSFER"
    transaction_reference: Optional[str] = None
    remarks: Optional[str] = None
    send_notifications: bool = True


class TeacherAiQuestionPaperRequest(BaseModel):
    title: Optional[str] = None
    class_id: int
    subject_id: int
    examination_id: Optional[int] = None
    topic: str = Field(..., min_length=2, max_length=240)
    chapters: Optional[str] = None
    syllabus_text: Optional[str] = None
    duration_minutes: int = Field(60, ge=15, le=240)
    total_marks: float = Field(20, gt=0, le=500)
    watermark_text: Optional[str] = None
    difficulty_level: str = "SCHOOL_STANDARD"
    chat_prompt: Optional[str] = None
    mcq_count: Optional[int] = Field(None, ge=0, le=50)
    fill_blank_count: Optional[int] = Field(None, ge=0, le=50)
    match_count: Optional[int] = Field(None, ge=0, le=20)
    match_marks: float = Field(4, ge=1, le=20)
    one_mark_count: Optional[int] = Field(None, ge=0, le=50)
    two_mark_count: Optional[int] = Field(None, ge=0, le=50)
    three_mark_count: Optional[int] = Field(None, ge=0, le=50)
    four_mark_count: Optional[int] = Field(None, ge=0, le=50)
    five_mark_count: Optional[int] = Field(None, ge=0, le=50)
    six_plus_mark_count: Optional[int] = Field(None, ge=0, le=20)


class StaffCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    username: str = Field(..., min_length=3, max_length=64)
    phone: str = Field(..., min_length=8, max_length=32)
    email: Optional[str] = None
    password: Optional[str] = None


class StaffSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=8, max_length=32)
    email: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None


class RevaluationCreateRequest(BaseModel):
    examination_id: int
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    request_type: str = "REVALUATION"  # REVALUATION | RE_ENTRY
    expected_marks: Optional[float] = Field(None, ge=0)
    reason: str = Field(..., min_length=3, max_length=1000)


class PublicRevaluationCreateRequest(BaseModel):
    token: str
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    request_type: str = "REVALUATION"  # REVALUATION | RE_ENTRY
    expected_marks: Optional[float] = Field(None, ge=0)
    reason: str = Field(..., min_length=3, max_length=1000)


class RevaluationReviewRequest(BaseModel):
    action: str  # APPROVE | REJECT
    updated_marks: Optional[float] = Field(None, ge=0)
    reviewer_remarks: Optional[str] = None
    send_notifications: bool = True


class StaffSendMarksNotificationRequest(BaseModel):
    student_id: int
    examination_id: Optional[int] = None
    send_sms_gateway: bool = True


class StudentCertificateCreateRequest(BaseModel):
    certificate_type: str  # COURSE_COMPLETION | HIGHEST_SCORING | GOOD_ATTENDANCE | ACADEMIC_MERIT | CUSTOM
    title: Optional[str] = None
    student_id: Optional[int] = None
    student_name: Optional[str] = None
    student_code: Optional[str] = None
    student_phone: Optional[str] = None
    class_name: Optional[str] = None
    achievement_details: Optional[str] = None
    score_or_attendance: Optional[str] = None
    award_date: Optional[date] = None


class StudentCertificateReviewRequest(BaseModel):
    action: str  # APPROVE | REJECT
    reviewer_remarks: Optional[str] = None
    send_notifications: bool = True


class ValuationFrontPageRequest(BaseModel):
    paper_id: Optional[int] = None
    title: str = "OFFICIAL EXAMINATION VALUATION SHEET"
    exam_name: str = ""
    class_name: str = ""
    subject_name: str = ""
    subject_code: Optional[str] = None
    exam_date: Optional[str] = None
    max_marks: float = Field(100, gt=0)
    duration_minutes: int = Field(180, gt=0)
    duration_text: Optional[str] = None
    num_questions: int = Field(10, ge=4, le=20)
    question_rows: Optional[int] = None
    register_boxes: int = Field(10, ge=4, le=16)
    valuator_name: Optional[str] = None
    instructions: Optional[str] = None


class BulkRecordDeleteRequest(BaseModel):
    record_type: str
    ids: List[int] = []
    delete_all: bool = False


class PortalWipeRequest(BaseModel):
    confirm_phrase: str = "DELETE EVERYTHING"
    keep_classes_subjects: bool = True
