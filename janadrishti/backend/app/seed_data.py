import json
import os
import secrets
from app.database import engine, SessionLocal, Base, ensure_schema_upgrades
from app.models import (
    AuditLog,
    DataSourceRecord,
    Department,
    FileAnalyticsRecord,
    Grievance,
    Office,
    RtiRequest,
    Service,
    ServiceApplication,
    TranslationSetting,
    TransparencyIndex,
    TransparencyIndicator,
    TransparencyScore,
    User,
)
from app.auth.utils import get_password_hash
from app.registry.websites import seed_government_websites
from app.services.knowledge_pipeline import bootstrap_verified_baseline_knowledge


def seed_file_analytics(db):
    """Idempotently seed Module C authorized demonstration dataset for file-movement analytics."""
    if db.query(FileAnalyticsRecord).first():
        return

    demo_files = [
        FileAnalyticsRecord(
            application_number="KA-REV-2026-1041",
            service_name="Khata Transfer",
            department="Revenue Department",
            district="Bengaluru Urban",
            office_name="Tahsildar Office, Bengaluru South",
            current_stage="REVENUE_INSPECTOR_VERIFICATION",
            elapsed_days=42,
            sla_days=30,
            status="DELAYED",
            anomaly_type="DWELL_BOTTLENECK",
            is_demo_data=True,
            stage_sequence_json=json.dumps([
                {"stage": "RECEIVED", "officer_role": "Sakala Counter", "dwell_days": 1, "expected_days": 1, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "CASEWORKER_SCRUTINY", "officer_role": "FDA", "dwell_days": 6, "expected_days": 4, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "REVENUE_INSPECTOR_VERIFICATION", "officer_role": "Revenue Inspector", "dwell_days": 35, "expected_days": 10, "is_discretionary": True, "status": "BOTTLENECK"},
            ]),
        ),
        FileAnalyticsRecord(
            application_number="KA-BBMP-2026-2088",
            service_name="Building Plan Sanction",
            department="Municipal Administration / BBMP",
            district="Bengaluru Urban",
            office_name="BBMP ARO Office, Jayanagar",
            current_stage="FIELD_INSPECTION_HOLD",
            elapsed_days=38,
            sla_days=30,
            status="DELAYED",
            anomaly_type="DISCRETIONARY_HOLD",
            is_demo_data=True,
            stage_sequence_json=json.dumps([
                {"stage": "RECEIVED", "officer_role": "AutoDCR", "dwell_days": 2, "expected_days": 2, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "FIELD_INSPECTION_HOLD", "officer_role": "Assistant Engineer", "dwell_days": 36, "expected_days": 12, "is_discretionary": True, "status": "HOLD"},
            ]),
        ),
        FileAnalyticsRecord(
            application_number="KA-REV-2026-3012",
            service_name="Income Certificate",
            department="Revenue Department",
            district="Mysuru",
            office_name="Tahsildar Office, Mysuru Urban",
            current_stage="COMPLETED",
            elapsed_days=5,
            sla_days=7,
            status="ON_TIME",
            anomaly_type=None,
            is_demo_data=True,
            stage_sequence_json=json.dumps([
                {"stage": "RECEIVED", "officer_role": "Nadakacheri", "dwell_days": 1, "expected_days": 1, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "VA_VERIFICATION", "officer_role": "Village Accountant", "dwell_days": 2, "expected_days": 3, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "TAHSILDAR_APPROVAL", "officer_role": "Tahsildar", "dwell_days": 2, "expected_days": 3, "is_discretionary": False, "status": "COMPLETED"},
            ]),
        ),
        FileAnalyticsRecord(
            application_number="KA-FCS-2026-4410",
            service_name="New Ration Card",
            department="Food & Civil Supplies",
            district="Kalaburagi",
            office_name="Food & Civil Supplies, Kalaburagi",
            current_stage="INSPECTOR_REASSIGNMENT",
            elapsed_days=27,
            sla_days=30,
            status="DELAYED",
            anomaly_type="REORDERED_STEP",
            is_demo_data=True,
            stage_sequence_json=json.dumps([
                {"stage": "RECEIVED", "officer_role": "Ahara Counter", "dwell_days": 2, "expected_days": 2, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "DEPUTY_APPROVAL_PRE_CHECK", "officer_role": "Deputy Director", "dwell_days": 5, "expected_days": 3, "is_discretionary": True, "status": "REORDERED"},
                {"stage": "INSPECTOR_REASSIGNMENT", "officer_role": "Food Inspector", "dwell_days": 20, "expected_days": 10, "is_discretionary": True, "status": "DELAYED"},
            ]),
        ),
        FileAnalyticsRecord(
            application_number="KA-REV-2026-5190",
            service_name="Khata Transfer",
            department="Revenue Department",
            district="Belagavi",
            office_name="Tahsildar Office, Belagavi Rural",
            current_stage="MUTATION_ORDER",
            elapsed_days=19,
            sla_days=30,
            status="ON_TIME",
            anomaly_type="SKIPPED_STEP",
            is_demo_data=True,
            stage_sequence_json=json.dumps([
                {"stage": "RECEIVED", "officer_role": "Sakala Counter", "dwell_days": 1, "expected_days": 1, "is_discretionary": False, "status": "COMPLETED"},
                {"stage": "CASEWORKER_SCRUTINY", "officer_role": "FDA", "dwell_days": 0, "expected_days": 4, "is_discretionary": False, "status": "SKIPPED"},
                {"stage": "MUTATION_ORDER", "officer_role": "Tahsildar", "dwell_days": 18, "expected_days": 15, "is_discretionary": True, "status": "IN_PROGRESS"},
            ]),
        ),
    ]
    db.add_all(demo_files)
    db.commit()


def seed_service_applications_and_indicators(db):
    """Idempotently seed demonstration ServiceApplications and TransparencyIndicators."""
    citizen = db.query(User).filter(User.role == "CITIZEN").first()
    if citizen and not db.query(ServiceApplication).first():
        apps = [
            ServiceApplication(
                user_id=citizen.id,
                service_id=1,
                application_number="APP-BBMP-2026-1102",
                gsc_number="GSC-KA-2026-00412",
                department="Revenue Department / BBMP / Municipal Administration",
                service_name="Khata Transfer",
                submission_date="2026-10-15",
                expected_completion_date="2026-11-19",
                recorded_status="Delayed",
                status_verification_source="CITIZEN_REPORTED",
                official_tracking_url="https://sakala.kar.nic.in/",
                notes="Filed online via Seva Sindhu; awaiting Revenue Inspector verification.",
                timeline_json=json.dumps([
                    {"date": "2026-10-15", "event": "Application Submitted", "status": "Submitted", "source": "CITIZEN_REPORTED"},
                    {"date": "2026-10-22", "event": "Assigned to Revenue Inspector", "status": "Under Review", "source": "CITIZEN_REPORTED"},
                    {"date": "2026-11-20", "event": "Passed 30-working-day Sakala SLA window", "status": "Delayed", "source": "CITIZEN_REPORTED"},
                ]),
            ),
            ServiceApplication(
                user_id=citizen.id,
                service_id=2,
                application_number="APP-NAD-2026-8831",
                gsc_number="RD00381029481",
                department="Revenue Department",
                service_name="Issue of Income Certificate",
                submission_date="2026-12-03",
                expected_completion_date="2026-12-11",
                recorded_status="Under Review",
                status_verification_source="CITIZEN_REPORTED",
                official_tracking_url="https://nadakacheri.karnataka.gov.in/",
                notes="Applied for student scholarship renewal.",
                timeline_json=json.dumps([
                    {"date": "2026-12-03", "event": "Submitted on Nadakacheri", "status": "Submitted", "source": "CITIZEN_REPORTED"},
                    {"date": "2026-12-05", "event": "Village Accountant Verification", "status": "Under Review", "source": "CITIZEN_REPORTED"},
                ]),
            ),
        ]
        db.add_all(apps)
        db.commit()

    if not db.query(TransparencyIndicator).first():
        indicators = [
            TransparencyIndicator(
                department="Food & Civil Supplies",
                district="Kalaburagi",
                office_name="Food & Civil Supplies, Kalaburagi",
                service_name="Issue of New Ration Card",
                period_label="2026-Q4",
                breach_rate_score=68.0,
                complaint_density_score=74.0,
                rti_pattern_score=58.0,
                digitization_gap_score=62.0,
                processing_variance_score=64.0,
                sample_size=410,
                is_demo_data=True,
            ),
            TransparencyIndicator(
                department="Municipal Administration / BBMP",
                district="Bengaluru Urban",
                office_name="BBMP ARO Office, Jayanagar",
                service_name="Building Plan Sanction",
                period_label="2026-Q4",
                breach_rate_score=52.0,
                complaint_density_score=60.0,
                rti_pattern_score=48.0,
                digitization_gap_score=38.0,
                processing_variance_score=55.0,
                sample_size=320,
                is_demo_data=True,
            ),
            TransparencyIndicator(
                department="Revenue Department",
                district="Bengaluru Urban",
                office_name="Tahsildar Office, Bengaluru South",
                service_name="Khata Transfer",
                period_label="2026-Q4",
                breach_rate_score=44.0,
                complaint_density_score=46.0,
                rti_pattern_score=39.0,
                digitization_gap_score=28.0,
                processing_variance_score=42.0,
                sample_size=520,
                is_demo_data=True,
            ),
            TransparencyIndicator(
                department="Revenue Department",
                district="Belagavi",
                office_name="Tahsildar Office, Belagavi Rural",
                service_name="Issue of Caste Certificate",
                period_label="2026-Q4",
                breach_rate_score=28.0,
                complaint_density_score=30.0,
                rti_pattern_score=None,  # Explicit missing indicator to demonstrate transparent handling
                digitization_gap_score=45.0,
                processing_variance_score=26.0,
                sample_size=145,
                is_demo_data=True,
            ),
            TransparencyIndicator(
                department="Transport Department",
                district="Bengaluru Urban",
                office_name="RTO Office, Koramangala",
                service_name="Issue of Driving License",
                period_label="2026-Q4",
                breach_rate_score=14.0,
                complaint_density_score=16.0,
                rti_pattern_score=12.0,
                digitization_gap_score=10.0,
                processing_variance_score=15.0,
                sample_size=680,
                is_demo_data=True,
            ),
            TransparencyIndicator(
                department="Revenue Department",
                district="Mysuru",
                office_name="Tahsildar Office, Mysuru Urban",
                service_name="Issue of Income Certificate",
                period_label="2026-Q4",
                breach_rate_score=10.0,
                complaint_density_score=11.0,
                rti_pattern_score=9.0,
                digitization_gap_score=8.0,
                processing_variance_score=12.0,
                sample_size=890,
                is_demo_data=True,
            ),
            # Historical period Q3 for trend comparison
            TransparencyIndicator(
                department="Revenue Department",
                district="Bengaluru Urban",
                office_name="Tahsildar Office, Bengaluru South",
                service_name="Khata Transfer",
                period_label="2026-Q3",
                breach_rate_score=49.0,
                complaint_density_score=50.0,
                rti_pattern_score=42.0,
                digitization_gap_score=34.0,
                processing_variance_score=47.0,
                sample_size=480,
                is_demo_data=True,
            ),
        ]
        db.add_all(indicators)
        db.commit()


def seed_departments_and_datasources(db):
    """Idempotently seed Departments, Translation pack defaults, and Data Source catalog."""
    if not db.query(Department).first():
        depts = [
            Department(code="REV", name="Revenue Department", name_kn="ಕಂದಾಯ ಇಲಾಖೆ", head_designation="Principal Secretary (Revenue)", official_portal_url="https://nadakacheri.karnataka.gov.in/", description="Caste, income, residence, Khata & land record services."),
            Department(code="MUNI", name="Municipal Administration / BBMP", name_kn="ನಗರಾಡಳಿತ / ಬಿಬಿಎಂಪಿ", head_designation="Chief Commissioner, BBMP", official_portal_url="https://sevasindhu.karnataka.gov.in/", description="Building plans, trade licenses, municipal water & property approvals."),
            Department(code="TRANS", name="Transport Department", name_kn="ಸಾರಿಗೆ ಇಲಾಖೆ", head_designation="Transport Commissioner", official_portal_url="https://parivahan.gov.in/", description="Driving licenses, vehicle registrations & permits."),
            Department(code="FCS", name="Food & Civil Supplies Department", name_kn="ಆಹಾರ ಮತ್ತು ನಾಗರಿಕ ಸರಬರಾಜು ಇಲಾಖೆ", head_designation="Commissioner (FCS)", official_portal_url="https://ahara.kar.nic.in/", description="Ration card issuance & public distribution services."),
            Department(code="ENERGY", name="Energy Department / BESCOM", name_kn="ಇಂಧನ ಇಲಾಖೆ / ಬೆಸ್ಕಾಂ", head_designation="Managing Director, BESCOM", official_portal_url="https://bescom.karnataka.gov.in/", description="Electricity connections & meter transfers."),
        ]
        db.add_all(depts)
        db.commit()

    if not db.query(DataSourceRecord).first():
        sources = [
            DataSourceRecord(name="Sakala Services Grounded Catalog", source_type="verified_rag", department="DPAR / Sakala Mission", url_or_path="app/ai/rules_catalog.json", verification_status="VERIFIED", is_active=True, record_count=11, description="Verified Karnataka Sakala SLA days, appellate authorities & documents."),
            DataSourceRecord(name="Official Government Portal Registry", source_type="official_registry", department="e-Governance Karnataka", url_or_path="government_websites table", verification_status="VERIFIED", is_active=True, record_count=22, description="Verified Karnataka & Central official portals (Seva Sindhu, Sakala, Bhoomi, UIDAI, etc.)."),
            DataSourceRecord(name="Module B Demonstration Indicators", source_type="demonstration_seed", department="Oversight Analytics", url_or_path="transparency_indicators table", verification_status="DEMONSTRATION_ONLY", is_active=True, record_count=7, description="Seeded benchmark metrics for academic demonstration (explicitly distinguished from live records)."),
            DataSourceRecord(name="Module C Authorized File-Movement Dataset", source_type="authorized_dataset", department="Oversight Clearance Only", url_or_path="file_analytics_records table", verification_status="DEMONSTRATION_ONLY", is_active=True, record_count=4, description="Restricted workflow dwell-time dataset requiring explicit officer clearance."),
        ]
        db.add_all(sources)
        db.commit()

    if not db.query(TranslationSetting).first():
        db.add_all([
            TranslationSetting(lang_code="kn", enabled=True, custom_overrides_json="{}"),
            TranslationSetting(lang_code="en", enabled=True, custom_overrides_json="{}"),
        ])
        db.commit()


def seed_offices(db):
    """Idempotently seed standardized Karnataka demonstration offices."""
    if db.query(Office).first():
        return
    depts = {d.name: d.dept_id for d in db.query(Department).all()}
    offices = [
        Office(office_code="KA-BLR-SOUTH-REV", office_name="Tahsildar Office, Bengaluru South", department_id=depts.get("Revenue Department"), department_name="Revenue Department", district="Bengaluru Urban", jurisdiction="Bengaluru South Taluk", office_type="Taluk Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
        Office(office_code="KA-BLR-JAY-BBMP", office_name="BBMP ARO Office, Jayanagar", department_id=depts.get("Municipal Administration / BBMP"), department_name="Municipal Administration / BBMP", district="Bengaluru Urban", jurisdiction="Jayanagar Sub-Division", office_type="Municipal ARO Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
        Office(office_code="KA-BLR-KOR-RTO", office_name="RTO Office, Koramangala", department_id=depts.get("Transport Department"), department_name="Transport Department", district="Bengaluru Urban", jurisdiction="KA-01 Bengaluru Central", office_type="Regional Transport Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
        Office(office_code="KA-MYS-URB-REV", office_name="Tahsildar Office, Mysuru Urban", department_id=depts.get("Revenue Department"), department_name="Revenue Department", district="Mysuru", jurisdiction="Mysuru Urban Taluk", office_type="Taluk Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
        Office(office_code="KA-MNG-URB-MUNI", office_name="Municipal Office, Mangaluru", department_id=depts.get("Municipal Administration / BBMP"), department_name="Municipal Administration / BBMP", district="Dakshina Kannada", jurisdiction="Mangaluru City Corporation", office_type="Municipal Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
        Office(office_code="KA-BLG-RUR-REV", office_name="Tahsildar Office, Belagavi Rural", department_id=depts.get("Revenue Department"), department_name="Revenue Department", district="Belagavi", jurisdiction="Belagavi Rural Taluk", office_type="Taluk Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
        Office(office_code="KA-KLB-FCS-01", office_name="Food & Civil Supplies, Kalaburagi", department_id=depts.get("Food & Civil Supplies Department"), department_name="Food & Civil Supplies Department", district="Kalaburagi", jurisdiction="Kalaburagi District", office_type="District Civil Supplies Office", is_active=True, source_classification="SYNTHETIC_DEMONSTRATION"),
    ]
    db.add_all(offices)
    db.commit()


def seed_db():
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        # Always ensure verified website registry and demo datasets are populated idempotently
        seed_government_websites(db)
        seed_file_analytics(db)
        seed_service_applications_and_indicators(db)
        seed_departments_and_datasources(db)
        seed_offices(db)
        bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)

        if db.query(User).first():
            print("Database already contains core data. Skipping duplicate seeding.")
            return

        print("Seeding initial accounts with high-entropy passwords (provision via scripts/manage_accounts.py)...")
        admin_pw = os.getenv("INITIAL_ADMIN_PASSWORD", "").strip() or secrets.token_urlsafe(18)
        citizen_pw = os.getenv("INITIAL_CITIZEN_PASSWORD", "").strip() or secrets.token_urlsafe(18)
        officer_pw = os.getenv("INITIAL_OFFICER_PASSWORD", "").strip() or secrets.token_urlsafe(18)
        admin_user = User(
            id=1,
            name="Janadrishti Admin",
            email="admin@janadrishti.in",
            password=get_password_hash(admin_pw),
            role="ADMIN",
            file_analytics_authorized=False,
            language_preference="en",
        )
        citizen_user = User(
            id=2,
            name="Darshan Srinivas",
            email="citizen@gmail.com",
            password=get_password_hash(citizen_pw),
            role="CITIZEN",
            file_analytics_authorized=False,
            language_preference="en",
        )
        officer_user = User(
            id=3,
            name="Tahsildar Gowda",
            email="officer@sakala.gov.in",
            password=get_password_hash(officer_pw),
            role="OFFICER",
            file_analytics_authorized=True,
            language_preference="kn",
        )
        db.add_all([admin_user, citizen_user, officer_user])
        db.commit()

        print("Seeding Sakala services...")
        services = [
            Service(
                service_id=1,
                service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)",
                department="Revenue Department (ಕಂದಾಯ)",
                sakala_deadline_days=30,
                description="Transfer of property title deed under BBMP / Municipal rules.",
            ),
            Service(
                service_id=2,
                service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)",
                department="Revenue Department (ಕಂದಾಯ)",
                sakala_deadline_days=7,
                description="Issuance of certificate validating annual family income.",
            ),
            Service(
                service_id=3,
                service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)",
                department="Revenue Department (ಕಂದಾಯ)",
                sakala_deadline_days=21,
                description="Issuance of community caste lineage certificate.",
            ),
            Service(
                service_id=4,
                service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)",
                department="Municipal Administration (ಪೌರಾಡಳಿತ)",
                sakala_deadline_days=30,
                description="Approval of residential and commercial structural blueprints.",
            ),
            Service(
                service_id=5,
                service_name="New Water Connection (ಹೊಸ ನೀರು ಸಂಪರ್ಕ)",
                department="Municipal Administration (ಪೌರಾಡಳಿತ)",
                sakala_deadline_days=15,
                description="Installation of municipal water pipeline to residence.",
            ),
            Service(
                service_id=6,
                service_name="Driving License Issue (ಚಾಲನಾ ಪರವಾನಗಿ ವಿತರಣೆ)",
                department="Transport Department (ಸಾರಿಗೆ)",
                sakala_deadline_days=15,
                description="Issuance of driving license card post road trial.",
            ),
            Service(
                service_id=7,
                service_name="New Ration Card (ಹೊಸ ಪಡಿತರ ಚೀಟಿ)",
                department="Food & Civil Supplies (ಆಹಾರ ಮತ್ತು ನಾಗರಿಕ ಸರಬರಾಜು)",
                sakala_deadline_days=30,
                description="Issuance of digital BPL/APL family cards.",
            ),
        ]
        db.add_all(services)
        db.commit()

        print("Seeding sample grievances and RTI requests...")
        g1 = Grievance(
            grievance_id=1,
            user_id=2,
            service_id=1,
            grievance_text="My BBMP Khata transfer application has been delayed for over 45 days without a status update.",
            generated_complaint="To,\nAppellate Authority,\nBBMP South Division,\n\nSubject: Appeal for Delayed Khata Transfer under Sakala Act 2011.\n\nDear Authority,\nMy Khata transfer application has exceeded the 30-day SLA limit. It has been 45 days with no action...",
            status="DELAYED",
            acknowledgment_number="GSC-KA-2026-00412",
        )
        g2 = Grievance(
            grievance_id=2,
            user_id=2,
            service_id=2,
            grievance_text="Applied for Income Certificate at Nada Kacheri and waiting beyond the 7-day Sakala timeline.",
            generated_complaint="To,\nChief Minister Grievance Cell,\niPGRS Cell,\n\nSubject: Pending Income Certificate past SLA.\n\nDear Sir,\nDespite submitting complete income details, the application has exceeded 7 days...",
            status="PENDING",
            acknowledgment_number="RD00381029481",
        )
        db.add_all([g1, g2])

        r1 = RtiRequest(
            rti_id=1,
            user_id=2,
            generated_rti="To,\nPublic Information Officer (PIO),\nOffice of the RTO Bangalore,\n\nSubject: RTI Application under Section 6(1) of RTI Act 2005.\n\nPlease provide: \n1. Complete file notes and progression history of my Driving License Application.\n2. Designations of officials holding the file since submission.",
            department="Transport Department",
            status="SUBMITTED",
        )
        db.add(r1)
        db.commit()

        print("Seeding Transparency Index (Office Rankings)...")
        scores = [
            TransparencyIndex(index_id=1, office_name="Tahsildar Office, Bengaluru South", service_name="Khata Transfer", breach_rate=28.5, complaint_density=42.0, digitization_gap=15.0, risk_score=36.4),
            TransparencyIndex(index_id=2, office_name="BBMP ARO Office, Jayanagar", service_name="Building Plan Sanction", breach_rate=34.0, complaint_density=58.0, digitization_gap=22.5, risk_score=48.2),
            TransparencyIndex(index_id=3, office_name="RTO Office, Koramangala", service_name="Driving License Issue", breach_rate=12.0, complaint_density=15.0, digitization_gap=5.0, risk_score=14.5),
            TransparencyIndex(index_id=4, office_name="Tahsildar Office, Mysuru Urban", service_name="Income Certificate", breach_rate=8.5, complaint_density=9.0, digitization_gap=2.0, risk_score=7.8),
            TransparencyIndex(index_id=5, office_name="Municipal Office, Mangaluru", service_name="New Water Connection", breach_rate=22.0, complaint_density=30.0, digitization_gap=18.0, risk_score=28.0),
            TransparencyIndex(index_id=6, office_name="Tahsildar Office, Belagavi Rural", service_name="Caste Certificate", breach_rate=19.5, complaint_density=26.0, digitization_gap=30.0, risk_score=29.2),
            TransparencyIndex(index_id=7, office_name="Food & Civil Supplies, Kalaburagi", service_name="New Ration Card", breach_rate=45.0, complaint_density=72.0, digitization_gap=40.0, risk_score=62.5),
        ]
        db.add_all(scores)
        db.commit()

        print("Seeding Audit Logs...")
        audit_logs = [
            AuditLog(log_id=1, action="DATABASE_INITIALIZATION", user_id=1),
            AuditLog(log_id=2, action="USER_REGISTRATION", user_id=2),
            AuditLog(log_id=3, action="GRIEVANCE_GENERATION", user_id=2),
        ]
        db.add_all(audit_logs)
        db.commit()
        seed_service_applications_and_indicators(db)

        print("Database seeded successfully via python module!")
    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    seed_db()
