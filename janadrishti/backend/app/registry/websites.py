"""Centralized, maintainable registry of verified official government portals + safe resolver."""

import json
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from app.models import GovernmentWebsite
from app.security import validate_safe_external_url

VERIFICATION_DATE = "2026-12-08"

INITIAL_GOVERNMENT_WEBSITES: List[Dict[str, Any]] = [
    {
        "slug": "seva-sindhu",
        "website_name": "Seva Sindhu (Government of Karnataka)",
        "verified_url": "https://sevasindhu.karnataka.gov.in/",
        "alternative_names": ["SevaSindhu", "Seva Sindhu Services", "Karnataka Guarantee Schemes Portal"],
        "kannada_names": ["ಸೇವಾ ಸಿಂಧು", "ಸೇವಾಸಿಂಧು", "ಸೇವಾ ಸಿಂಧು ಪೋರ್ಟಲ್"],
        "search_keywords": [
            "seva sindhu", "sevasindhu", "income certificate", "caste certificate",
            "gruha lakshmi", "gruha jyothi", "shakti", "yuva nidhi", "apply online karnataka",
            "aadaya pramana patra", "jati pramana patra", "ಸೇವಾ ಸಿಂಧು", "ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ", "ಜಾತಿ ಪ್ರಮಾಣಪತ್ರ",
        ],
        "department": "Department of Personnel & Administrative Reforms (e-Governance), Govt of Karnataka",
        "description": "Karnataka's unified single-window portal for citizen services, certificates, and state welfare guarantee schemes.",
        "available_services": [
            "Income Certificate",
            "Caste Certificate",
            "Domicile / Residence Certificate",
            "Karnataka Guarantee Schemes",
            "Departmental Citizen Services & Application Tracking",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Government of Karnataka e-Governance Portal",
        "is_official": True,
    },
    {
        "slug": "sakala",
        "website_name": "Sakala Services Portal (Karnataka)",
        "verified_url": "https://sakala.kar.nic.in/",
        "alternative_names": ["Sakala", "Sakala Mission", "Karnataka Guarantee of Services to Citizens"],
        "kannada_names": ["ಸಕಾಲ", "ಸಕಾಲ ಸೇವೆಗಳು", "ಸಕಾಲ ಪೋರ್ಟಲ್"],
        "search_keywords": [
            "sakala", "gsc number", "sakala status", "sakala deadline", "sla", "sakala appeal",
            "sakala website", "ಸಕಾಲ", "ಸಕಾಲ ವೆಬ್‌ಸೈಟ್",
        ],
        "department": "Sakala Mission, Department of Personnel & Administrative Reforms, Govt of Karnataka",
        "description": "Official portal for the Karnataka Sakala Services Act, 2011 guaranteeing time-bound delivery of notified citizen services and GSC status tracking.",
        "available_services": [
            "Track Sakala GSC Application Status",
            "Check Notified Sakala Service SLAs",
            "First & Second Appellate Authority Information",
            "Sakala Guarantee Reports",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check (sakala.kar.nic.in active; legacy sakala.karnataka.gov.in inactive)",
        "is_official": True,
    },
    {
        "slug": "ipgrs-janaspandana",
        "website_name": "Janaspandana / iPGRS Karnataka",
        "verified_url": "https://ipgrs.karnataka.gov.in/",
        "alternative_names": ["Janaspandana", "iPGRS", "Integrated Public Grievance Redressal System", "CM Grievance Cell"],
        "kannada_names": ["ಜನಸ್ಪಂದನ", "ಐಪಿಜಿಆರ್‌ಎಸ್", "ಸಾರ್ವಜನಿಕ ಕುಂದುಕೊರತೆ"],
        "search_keywords": [
            "janaspandana", "ipgrs", "grievance karnataka", "cm grievance", "complaint karnataka",
            "ಜನಸ್ಪಂದನ", "ದೂರು",
        ],
        "department": "Department of Personnel & Administrative Reforms, Govt of Karnataka",
        "description": "Integrated Public Grievance Redressal System (Janaspandana) for lodging and tracking citizen grievances across Karnataka departments.",
        "available_services": [
            "File Citizen Grievance",
            "Track Grievance Redressal Status",
            "Department-wise Grievance Escalation",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Official Karnataka iPGRS Portal",
        "is_official": True,
    },
    {
        "slug": "karnataka-lokayukta",
        "website_name": "Karnataka Lokayukta",
        "verified_url": "https://lokayukta.karnataka.gov.in/",
        "alternative_names": ["Lokayukta", "Lokayukta Karnataka"],
        "kannada_names": ["ಕರ್ನಾಟಕ ಲೋಕಾಯುಕ್ತ", "ಲೋಕಾಯುಕ್ತ"],
        "search_keywords": [
            "lokayukta", "karnataka lokayukta", "maladministration", "vigilance complaint", "ಲೋಕಾಯುಕ್ತ",
        ],
        "department": "Institution of Karnataka Lokayukta",
        "description": "Statutory anti-maladministration and public accountability authority of Karnataka for grievance investigation and public oversight.",
        "available_services": [
            "Complaint Filing Guidelines (Form I & II)",
            "Cause List & Case Status",
            "Lokayukta Act & Procedures",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Official Karnataka Lokayukta Portal",
        "is_official": True,
    },
    {
        "slug": "karnataka-rti",
        "website_name": "RTI Online Karnataka",
        "verified_url": "https://rtionline.karnataka.gov.in/",
        "alternative_names": ["Karnataka RTI", "RTI Karnataka Portal", "Right to Information Karnataka"],
        "kannada_names": ["ಕರ್ನಾಟಕ ಆರ್‌ಟಿಐ", "ಮಾಹಿತಿ ಹಕ್ಕು ಪೋರ್ಟಲ್"],
        "search_keywords": [
            "rti karnataka", "karnataka rti", "rtionline", "right to information", "pio",
            "first appeal rti", "ಆರ್‌ಟಿಐ", "ಮಾಹಿತಿ ಹಕ್ಕು",
        ],
        "department": "Centre for e-Governance / Karnataka Information Commission",
        "description": "Official portal to submit online Right to Information (RTI) applications and first appeals to Karnataka state public authorities.",
        "available_services": [
            "Submit Online RTI Request (Section 6(1))",
            "Submit First Appeal",
            "Track RTI Application Status",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Official Karnataka RTI Online Portal",
        "is_official": True,
    },
    {
        "slug": "karnataka-eoffice",
        "website_name": "Karnataka eOffice Citizen Portal",
        "verified_url": "https://eoffice.karnataka.gov.in/",
        "alternative_names": ["eOffice Karnataka", "Karnataka eOffice"],
        "kannada_names": ["ಕರ್ನಾಟಕ ಇ-ಆಫೀಸ್", "ಇ-ಕಚೇರಿ"],
        "search_keywords": [
            "eoffice", "e-office", "eoffice karnataka", "file tracking", "ಇ-ಆಫೀಸ್",
        ],
        "department": "Centre for e-Governance, Govt of Karnataka",
        "description": "Digital file workflow and administrative office portal for Government of Karnataka departments (note: external public access may be network-restricted or intermittent).",
        "available_services": [
            "Government File Workflow Portal",
            "Departmental Subdomain Directory",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "OFFICIAL_PORTAL_TIMEOUT",
        "source": "Official Govt of Karnataka district directory (eoffice.karnataka.gov.in; public probe timed out on external network)",
        "is_official": True,
    },
    {
        "slug": "ceg-karnataka",
        "website_name": "Centre for e-Governance (CeG) Karnataka",
        "verified_url": "https://ceg.karnataka.gov.in/",
        "alternative_names": ["CeG", "Centre for e-Governance", "Karnataka e-Governance"],
        "kannada_names": ["ಇ-ಆಡಳಿತ ಕೇಂದ್ರ", "ಸಿಇಜಿ ಕರ್ನಾಟಕ"],
        "search_keywords": [
            "ceg", "centre for e-governance", "center for e-governance", "karnataka e-governance",
            "ಇ-ಆಡಳಿತ",
        ],
        "department": "Department of Personnel & Administrative Reforms (e-Governance)",
        "description": "Nodal agency implementing digital public infrastructure, Seva Sindhu, Karnataka One, and state IT policies in Karnataka.",
        "available_services": [
            "State e-Governance Initiatives",
            "Citizen Portal Links",
            "Circulars & Tenders",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + CeG Government of Karnataka",
        "is_official": True,
    },
    {
        "slug": "nadakacheri",
        "website_name": "Nadakacheri (Atalji Janasnehi Kendra)",
        "verified_url": "https://nadakacheri.karnataka.gov.in/",
        "alternative_names": ["Nada Kacheri", "AJSK", "Atalji Janasnehi Kendra"],
        "kannada_names": ["ನಾಡಕಚೇರಿ", "ಅಟಲ್‌ಜಿ ಜನಸ್ನೇಹಿ ಕೇಂದ್ರ"],
        "search_keywords": [
            "nadakacheri", "nada kacheri", "ajsk", "atalji", "caste certificate status",
            "income certificate status", "ನಾಡಕಚೇರಿ",
        ],
        "department": "Revenue Department, Govt of Karnataka",
        "description": "Atalji Janasnehi Kendra (Nadakacheri) portal for Revenue Department certificates, caste/income verification, and status tracking.",
        "available_services": [
            "Apply for Revenue Certificates",
            "Track AJSK Application Status",
            "Download Digitally Signed Certificates",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Revenue Department GoK",
        "is_official": True,
    },
    {
        "slug": "bhoomi",
        "website_name": "Bhoomi (Karnataka Land Records)",
        "verified_url": "https://landrecords.karnataka.gov.in/",
        "alternative_names": ["Bhoomi", "Bhoomi RTC", "Pahani", "Karnataka Land Records"],
        "kannada_names": ["ಭೂಮಿ", "ಪಹಣಿ", "ಭೂ ದಾಖಲೆಗಳು"],
        "search_keywords": [
            "bhoomi", "rtc", "pahani", "mutation", "land records", "ಭೂಮಿ", "ಪಹಣಿ",
        ],
        "department": "Revenue Department (Bhoomi Monitoring Cell), Govt of Karnataka",
        "description": "Official portal for Karnataka agricultural land records, RTC (Pahani), mutation status, and survey documents.",
        "available_services": [
            "View RTC / Pahani & MR",
            "Check Mutation Status",
            "i-RTC Services",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Land Records Karnataka",
        "is_official": True,
    },
    {
        "slug": "kaveri-online",
        "website_name": "Kaveri Online Services (Kaveri 2.0)",
        "verified_url": "https://kaveri.karnataka.gov.in/",
        "alternative_names": ["Kaveri", "Kaveri 2.0", "Kaveri Online", "Sub-Registrar Karnataka"],
        "kannada_names": ["ಕಾವೇರಿ", "ಕಾವೇರಿ ಆನ್‌ಲೈನ್ ಸೇವೆಗಳು"],
        "search_keywords": [
            "kaveri", "kaveri online", "encumbrance certificate", "ec", "property registration",
            "stamp duty", "sale deed", "ಕಾವೇರಿ", "ಋಣಭಾರ ಪ್ರಮಾಣಪತ್ರ",
        ],
        "department": "Department of Stamps and Registration, Govt of Karnataka",
        "description": "Official portal for property registration, Encumbrance Certificate (EC), Certified Copies (CC), and stamp duty estimation in Karnataka.",
        "available_services": [
            "Property Registration Appointment",
            "Online Encumbrance Certificate (EC)",
            "Certified Copy (CC) of Registered Deeds",
            "Guidance Value & Fee Calculator",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check (kaveri.karnataka.gov.in active; legacy kaverionline timed out)",
        "is_official": True,
    },
    {
        "slug": "karnataka-one",
        "website_name": "Karnataka One",
        "verified_url": "https://www.karnatakaone.gov.in/",
        "alternative_names": ["KarnatakaOne", "K1 Portal"],
        "kannada_names": ["ಕರ್ನಾಟಕ ಒನ್"],
        "search_keywords": [
            "karnataka one", "karnatakaone", "utility bills", "civic services karnataka", "ಕರ್ನಾಟಕ ಒನ್",
        ],
        "department": "Directorate of Electronic Delivery of Citizen Services (EDCS), Govt of Karnataka",
        "description": "Integrated citizen service portal across Karnataka cities for utility bill payments, municipal taxes, and G2C applications.",
        "available_services": [
            "Electricity & Water Bill Payment",
            "Property Tax Payment",
            "Citizen Certificates & Police Services",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + EDCS Govt of Karnataka",
        "is_official": True,
    },
    {
        "slug": "bangalore-one",
        "website_name": "Bangalore One (via Karnataka One Portal)",
        "verified_url": "https://www.karnatakaone.gov.in/",
        "alternative_names": ["BangaloreOne", "Bengaluru One", "B1 Portal"],
        "kannada_names": ["ಬೆಂಗಳೂರು ಒನ್"],
        "search_keywords": [
            "bangalore one", "bangaloreone", "bengaluru one", "bbmp bill", "ಬೆಂಗಳೂರು ಒನ್",
        ],
        "department": "Directorate of Electronic Delivery of Citizen Services (EDCS), Govt of Karnataka",
        "description": "Bangalore One online services are unified under the official Karnataka One portal (the legacy bangaloreone.gov.in domain is no longer reachable).",
        "available_services": [
            "BESCOM & BWSSB Bill Payments",
            "BBMP Property Tax",
            "Citizen Service Center Locator",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check on karnatakaone.gov.in (legacy bangaloreone.gov.in unreachable)",
        "is_official": True,
    },
    {
        "slug": "uidai",
        "website_name": "UIDAI (Aadhaar Official Portal)",
        "verified_url": "https://uidai.gov.in/",
        "alternative_names": ["Aadhaar", "MyAadhaar", "Unique Identification Authority of India"],
        "kannada_names": ["ಆಧಾರ್", "ಯುಐಡಿಎಐ"],
        "search_keywords": [
            "uidai", "aadhaar", "aadhar", "myaadhaar", "e-aadhaar", "aadhaar update", "ಆಧಾರ್",
        ],
        "department": "Unique Identification Authority of India, Govt of India",
        "description": "Official portal for Aadhaar enrolment, document updates, e-Aadhaar download, PVC card order, and verification.",
        "available_services": [
            "Download e-Aadhaar",
            "Check Aadhaar Update Status",
            "Book Appointment at Aadhaar Seva Kendra",
            "Verify Aadhaar / Biometric Lock",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + UIDAI Official Portal",
        "is_official": True,
    },
    {
        "slug": "digilocker",
        "website_name": "DigiLocker",
        "verified_url": "https://www.digilocker.gov.in/",
        "alternative_names": ["DigiLocker India", "Digital Locker"],
        "kannada_names": ["ಡಿಜಿಲಾಕರ್"],
        "search_keywords": [
            "digilocker", "digital locker", "driving license digital", "marksheet", "ಡಿಜಿಲಾಕರ್",
        ],
        "department": "Ministry of Electronics & Information Technology (MeitY), Govt of India",
        "description": "National Digital Wallet for authentic digital certificates (Aadhaar, PAN, Driving License, SSLC/PUC marks cards, RC).",
        "available_services": [
            "Access Issued Digital Documents",
            "Verify Documents via QR",
            "Pull Karnataka State Certificates",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + MeitY Official Portal",
        "is_official": True,
    },
    {
        "slug": "umang",
        "website_name": "UMANG (Unified Mobile Application for New-age Governance)",
        "verified_url": "https://web.umang.gov.in/",
        "alternative_names": ["UMANG Portal", "UMANG India"],
        "kannada_names": ["ಉಮಂಗ್", "ಯುಮಾಂಗ್"],
        "search_keywords": [
            "umang", "epfo", "unified mobile", "central state services", "ಉಮಂಗ್",
        ],
        "department": "Ministry of Electronics & Information Technology (MeitY) & NeGD",
        "description": "Unified platform bringing Central and State government services (EPFO, ration card, certificates, pension) into one interface.",
        "available_services": [
            "EPFO Passbook & Claims",
            "Central & State Citizen Services",
            "DigiLocker Integration",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check (umang.gov.in resolves to web.umang.gov.in)",
        "is_official": True,
    },
    {
        "slug": "passport-seva",
        "website_name": "Passport Seva",
        "verified_url": "https://www.passportindia.gov.in/",
        "alternative_names": ["Passport India", "Passport Seva Kendra", "PSK"],
        "kannada_names": ["ಪಾಸ್‌ಪೋರ್ಟ್ ಸೇವಾ"],
        "search_keywords": [
            "passport", "passport seva", "psk", "passport renewal", "police clearance", "ಪಾಸ್‌ಪೋರ್ಟ್",
        ],
        "department": "Ministry of External Affairs, Govt of India",
        "description": "Official Government of India portal for fresh passport applications, renewals, appointment booking, and tracking.",
        "available_services": [
            "Apply for Fresh / Re-issue Passport",
            "Schedule PSK / POPSK Appointment",
            "Track Application Status",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Ministry of External Affairs",
        "is_official": True,
    },
    {
        "slug": "cpgrams",
        "website_name": "CPGRAMS (Centralized Public Grievance Redress and Monitoring System)",
        "verified_url": "https://pgportal.gov.in/",
        "alternative_names": ["PG Portal", "CPGRAMS", "Central Grievance Portal"],
        "kannada_names": ["ಸಿಪಿಗ್ರಾಮ್ಸ್", "ಕೇಂದ್ರ ಸಾರ್ವಜನಿಕ ಕುಂದುಕೊರತೆ"],
        "search_keywords": [
            "cpgrams", "pgportal", "central grievance", "public grievance india",
        ],
        "department": "Department of Administrative Reforms & Public Grievances (DARPG), Govt of India",
        "description": "24x7 online platform to lodge grievances against Central Ministries, Departments, and State Governments.",
        "available_services": [
            "Lodge Central / State Grievance",
            "Track Grievance Status",
            "Submit Appeal on Closed Grievance",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + DARPG Official Portal",
        "is_official": True,
    },
    {
        "slug": "nsp",
        "website_name": "National Scholarship Portal (NSP)",
        "verified_url": "https://scholarships.gov.in/",
        "alternative_names": ["NSP", "National Scholarship Portal India"],
        "kannada_names": ["ರಾಷ್ಟ್ರೀಯ ವಿದ್ಯಾರ್ಥಿವೇತನ ಪೋರ್ಟಲ್"],
        "search_keywords": [
            "nsp", "scholarship", "national scholarship", "student scholarship", "ವಿದ್ಯಾರ್ಥಿವೇತನ",
        ],
        "department": "Ministry of Electronics & Information Technology / Dept of Higher Education",
        "description": "One-stop portal for Central, UGC/AICTE, and State scholarship schemes from application to Direct Benefit Transfer.",
        "available_services": [
            "One-Time Registration (OTR)",
            "Apply for Scholarships",
            "Track Disbursement Status",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Official NSP Portal",
        "is_official": True,
    },
    {
        "slug": "income-tax",
        "website_name": "Income Tax Department e-Filing Portal",
        "verified_url": "https://www.incometax.gov.in/",
        "alternative_names": ["Income Tax India", "ITR Portal", "e-Filing Income Tax"],
        "kannada_names": ["ಆದಾಯ ತೆರಿಗೆ ಇಲಾಖೆ"],
        "search_keywords": [
            "income tax", "itr", "pan aadhaar link", "e-filing", "tax refund", "ಆದಾಯ ತೆರಿಗೆ",
        ],
        "department": "Central Board of Direct Taxes (CBDT), Ministry of Finance, Govt of India",
        "description": "Official Income Tax India e-filing portal for ITR filing, PAN-Aadhaar linking, Form 26AS/AIS, and refund tracking.",
        "available_services": [
            "File Income Tax Return (ITR)",
            "Link PAN with Aadhaar",
            "Instant e-PAN & Refund Status",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + Income Tax Department GoI",
        "is_official": True,
    },
    {
        "slug": "eci",
        "website_name": "Election Commission of India (ECI)",
        "verified_url": "https://www.eci.gov.in/",
        "alternative_names": ["ECI", "Voter Portal", "Election Commission"],
        "kannada_names": ["ಭಾರತದ ಚುನಾವಣಾ ಆಯೋಗ", "ಮತದಾರರ ಪೋರ್ಟಲ್"],
        "search_keywords": [
            "eci", "election commission", "voter id", "epic", "electoral roll", "ಚುನಾವಣಾ ಆಯೋಗ", "ಮತದಾರರ ಗುರುತಿನ ಚೀಟಿ",
        ],
        "department": "Election Commission of India",
        "description": "Official website of the Election Commission of India with access to voter registration, EPIC download, and election updates.",
        "available_services": [
            "Voter Registration (Form 6)",
            "Search Name in Electoral Roll",
            "Download e-EPIC",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + ECI Official Portal",
        "is_official": True,
    },
    {
        "slug": "rbi",
        "website_name": "Reserve Bank of India (RBI)",
        "verified_url": "https://www.rbi.org.in/",
        "alternative_names": ["RBI", "Reserve Bank", "RBI Ombudsman"],
        "kannada_names": ["ಭಾರತೀಯ ರಿಸರ್ವ್ ಬ್ಯಾಂಕ್", "ಆರ್‌ಬಿಐ"],
        "search_keywords": [
            "rbi", "reserve bank", "banking ombudsman", "repo rate", "ಆರ್‌ಬಿಐ",
        ],
        "department": "Reserve Bank of India",
        "description": "Official portal of India's central bank for monetary policy, banking regulations, consumer education, and Integrated Ombudsman.",
        "available_services": [
            "RBI Press Releases & Circulars",
            "CMS / Banking Ombudsman",
            "Financial Literacy & IFSC Search",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + RBI Official Website",
        "is_official": True,
    },
    {
        "slug": "india-gov",
        "website_name": "India.gov.in (National Portal of India)",
        "verified_url": "https://www.india.gov.in/",
        "alternative_names": ["National Portal of India", "India Gov"],
        "kannada_names": ["ಭಾರತದ ರಾಷ್ಟ್ರೀಯ ಪೋರ್ಟಲ್"],
        "search_keywords": [
            "india.gov.in", "national portal", "indian government", "central schemes",
        ],
        "department": "National Informatics Centre (NIC), MeitY, Govt of India",
        "description": "Single-point national gateway to Central and State government websites, schemes, forms, and citizen services.",
        "available_services": [
            "Government Directory",
            "National Citizen Services Search",
            "Acts, Rules & Schemes",
        ],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "VERIFIED_ACTIVE",
        "source": "HTTP 200 live check + NIC National Portal",
        "is_official": True,
    },
]

# Trusted non-government public websites (explicitly distinguished as non-official)
TRUSTED_GENERAL_WEBSITES: List[Dict[str, Any]] = [
    {
        "slug": "google",
        "website_name": "Google Search",
        "verified_url": "https://www.google.com/",
        "alternative_names": ["Google"],
        "kannada_names": ["ಗೂಗಲ್"],
        "search_keywords": ["google", "ಗೂಗಲ್"],
        "department": "External Public Search Engine (Non-Government)",
        "description": "General web search engine. Not an official government website.",
        "available_services": ["General Web Search"],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "GENERAL_PUBLIC_SITE",
        "source": "Public trusted navigation allowlist (Non-Government)",
        "is_official": False,
    },
    {
        "slug": "youtube",
        "website_name": "YouTube",
        "verified_url": "https://www.youtube.com/",
        "alternative_names": ["YouTube"],
        "kannada_names": ["ಯೂಟ್ಯೂಬ್"],
        "search_keywords": ["youtube", "ಯೂಟ್ಯೂಬ್"],
        "department": "External Video Platform (Non-Government)",
        "description": "Public video streaming platform. Not an official government website.",
        "available_services": ["Video Streaming"],
        "verification_date": VERIFICATION_DATE,
        "verification_status": "GENERAL_PUBLIC_SITE",
        "source": "Public trusted navigation allowlist (Non-Government)",
        "is_official": False,
    },
]


def _serialize_website_row(row: GovernmentWebsite) -> Dict[str, Any]:
    def _parse_list(val: Optional[str]) -> List[str]:
        if not val:
            return []
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []

    return {
        "id": row.id,
        "slug": row.slug,
        "website_name": row.website_name,
        "verified_url": row.verified_url,
        "alternative_names": _parse_list(row.alternative_names),
        "kannada_names": _parse_list(row.kannada_names),
        "search_keywords": _parse_list(row.search_keywords),
        "department": row.department,
        "description": row.description,
        "available_services": _parse_list(row.available_services),
        "verification_date": row.verification_date,
        "verification_status": row.verification_status,
        "source": row.source,
        "is_official": bool(row.is_official),
        "updated_at": row.updated_at,
    }


def seed_government_websites(db: Session) -> None:
    """Idempotently ensure all 22 official websites exist in the DB registry."""
    existing_slugs = {s for (s,) in db.query(GovernmentWebsite.slug).all()}
    added = 0
    for item in INITIAL_GOVERNMENT_WEBSITES:
        if item["slug"] in existing_slugs:
            continue
        ok, safe_url = validate_safe_external_url(item["verified_url"])
        if not ok:
            continue
        db.add(
            GovernmentWebsite(
                slug=item["slug"],
                website_name=item["website_name"],
                verified_url=safe_url,
                alternative_names=json.dumps(item["alternative_names"], ensure_ascii=False),
                kannada_names=json.dumps(item["kannada_names"], ensure_ascii=False),
                search_keywords=json.dumps(item["search_keywords"], ensure_ascii=False),
                department=item["department"],
                description=item["description"],
                available_services=json.dumps(item["available_services"], ensure_ascii=False),
                verification_date=item["verification_date"],
                verification_status=item["verification_status"],
                source=item["source"],
                is_official=item["is_official"],
            )
        )
        added += 1
    if added:
        db.commit()


def list_all_websites(db: Optional[Session] = None, include_general: bool = False) -> List[Dict[str, Any]]:
    if db is not None:
        rows = db.query(GovernmentWebsite).order_by(GovernmentWebsite.website_name.asc()).all()
        if rows:
            items = [_serialize_website_row(r) for r in rows]
        else:
            items = [dict(x, id=idx + 1, updated_at=None) for idx, x in enumerate(INITIAL_GOVERNMENT_WEBSITES)]
    else:
        items = [dict(x, id=idx + 1, updated_at=None) for idx, x in enumerate(INITIAL_GOVERNMENT_WEBSITES)]

    if include_general:
        items = items + [dict(x, id=1000 + idx, updated_at=None) for idx, x in enumerate(TRUSTED_GENERAL_WEBSITES)]
    return items


def resolve_website_candidates(
    query: str, db: Optional[Session] = None, include_general: bool = True
) -> List[Tuple[int, Dict[str, Any]]]:
    """Score and rank verified websites against a natural-language navigation or lookup query."""
    if not query:
        return []

    q_lower = query.lower().strip()
    # Clean common navigation filler words
    cleaned = re.sub(
        r"\b(open|go to|take me to|navigate to|visit|show me|launch|website|portal|page|official|the|my|karnataka|please|madi|madu|tere|tegeyiri|ತೆರೆಯಿರಿ|ಹೋಗಿ)\b",
        " ",
        q_lower,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    tokens = [tok for tok in re.split(r"[\s,./?!]+", q_lower) if len(tok) >= 2]

    candidates = list_all_websites(db=db, include_general=include_general)
    scored: List[Tuple[int, Dict[str, Any]]] = []

    for site in candidates:
        score = 0
        name_lower = site["website_name"].lower()
        slug_lower = site["slug"].lower().replace("-", " ")
        alt_lower = [a.lower() for a in site.get("alternative_names", [])]
        kn_lower = [k.lower() for k in site.get("kannada_names", [])]
        kw_lower = [k.lower() for k in site.get("search_keywords", [])]
        svc_lower = [s.lower() for s in site.get("available_services", [])]

        # Exact or strong substring matches
        if slug_lower in q_lower or (cleaned and cleaned == slug_lower):
            score += 60
        if name_lower in q_lower or (cleaned and cleaned in name_lower and len(cleaned) >= 3):
            score += 50
        for alt in alt_lower:
            if alt in q_lower:
                score += 48
            elif cleaned and len(cleaned) >= 3 and cleaned in alt:
                score += 25
        for kn in kn_lower:
            if kn in q_lower:
                score += 55
        for kw in kw_lower:
            if kw in q_lower:
                score += 35 if len(kw) > 4 else 22
        for svc in svc_lower:
            if svc in q_lower:
                score += 24

        # Token overlaps
        for tok in tokens:
            if tok in ("portal", "website", "site", "online", "government", "karnataka", "india", "service", "certificate", "application"):
                continue
            if tok == slug_lower or tok in alt_lower or tok in kw_lower:
                score += 18
            elif tok in name_lower:
                score += 10
            elif any(tok in s for s in svc_lower):
                score += 8

        # Disambiguate Bangalore One vs Karnataka One
        if "bangalore" in q_lower or "bengaluru" in q_lower or "ಬೆಂಗಳೂರು ಒನ್" in q_lower:
            if site["slug"] == "bangalore-one":
                score += 40
        if "income certificate" in q_lower or "caste certificate" in q_lower or "ಆದಾಯ" in q_lower or "ಜಾತಿ" in q_lower:
            if site["slug"] == "seva-sindhu":
                score += 25
        if "ration" in q_lower:
            # No Ahara entry in the 22 list, but Seva Sindhu / UMANG handles citizen portal requests
            pass

        if score > 0:
            scored.append((score, site))

    scored.sort(key=lambda item: (item[0], 1 if item[1].get("is_official") else 0), reverse=True)
    return scored
