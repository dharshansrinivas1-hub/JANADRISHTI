-- Janadrishti Seed Data Script for MySQL
USE janadrishti_db;

-- Clear existing data
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE audit_logs;
TRUNCATE TABLE transparency_index;
TRUNCATE TABLE rti_requests;
TRUNCATE TABLE grievances;
TRUNCATE TABLE services;
TRUNCATE TABLE users;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Provision Users via scripts/manage_accounts.py (no hardcoded credentials stored in SQL seed scripts)

-- 2. Insert Services (Sakala SLA Database)
INSERT INTO services (service_id, service_name, department, sakala_deadline_days, description) VALUES
(1, 'Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)', 'Revenue Department (ಕಂದಾಯ)', 30, 'Transfer of property title deed under BBMP / Municipal rules.'),
(2, 'Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)', 'Revenue Department (ಕಂದಾಯ)', 7, 'Issuance of certificate validating annual family income.'),
(3, 'Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)', 'Revenue Department (ಕಂದಾಯ)', 21, 'Issuance of community cast lineage certificate.'),
(4, 'Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)', 'Municipal Administration (ಪೌರಾಡಳಿತ)', 30, 'Approval of residential and commercial structural blueprints.'),
(5, 'New Water Connection (ಹೊಸ ನೀರು ಸಂಪರ್ಕ)', 'Municipal Administration (ಪೌರಾಡಳಿತ)', 15, 'Installation of municipal water pipeline to residence.'),
(6, 'Driving License Issue (ಚಾಲನಾ ಪರವಾನಗಿ ವಿತರಣೆ)', 'Transport Department (ಸಾರಿಗೆ)', 15, 'Issuance of driving license card post road trial.'),
(7, 'New Ration Card (ಹೊಸ ಪಡಿತರ ಚೀಟಿ)', 'Food & Civil Supplies (ಆಹಾರ ಮತ್ತು ನಾಗರಿಕ ಸರಬರಾಜು)', 30, 'Issuance of digital BPL/APL family cards.');

-- 3. Insert Sample Grievances
INSERT INTO grievances (grievance_id, user_id, service_id, grievance_text, generated_complaint, status) VALUES
(1, 2, 1, 'My BBMP Khata transfer application has been delayed for over 45 days. The revenue inspector demands multiple visits and has not given a valid update.', 'To,\nAppellate Authority,\nBBMP South Division,\n\nSubject: Appeal for Delayed Khata Transfer under Sakala Act 2011.\n\nDear Authority,\nMy Khata transfer application has exceeded the 30-day SLA limit. It has been 45 days with no action...', 'DELAYED'),
(2, 2, 2, 'Applied for Income Certificate at Nada Kacheri but VA is not issuing the certificate despite uploading salary slip.', 'To,\nChief Minister Grievance Cell,\niPGRS Cell,\n\nSubject: Official negligence in issuing Income Certificate.\n\nDear Sir,\nDespite submitting complete income details, the Village Accountant has failed to issue the certificate within 7 days...', 'PENDING');

-- 4. Insert Sample RTI Requests
INSERT INTO rti_requests (rti_id, user_id, generated_rti, department, status) VALUES
(1, 2, 'To,\nPublic Information Officer (PIO),\nOffice of the RTO Bangalore,\n\nSubject: RTI Application under Section 6(1) of RTI Act 2005.\n\nPlease provide: \n1. Complete file notes and progression history of my Driving License Application number KA-DL-10023.\n2. Names of officers who held my application file since submission.', 'Transport Department', 'SUBMITTED');

-- 5. Insert Transparency Index (Office Rankings & Digitization analysis)
INSERT INTO transparency_index (index_id, office_name, service_name, breach_rate, complaint_density, digitization_gap, risk_score) VALUES
('1', 'Tahsildar Office, Bengaluru South', 'Khata Transfer', 28.5, 42.0, 15.0, 36.4),
('2', 'BBMP ARO Office, Jayanagar', 'Building Plan Sanction', 34.0, 58.0, 22.5, 48.2),
('3', 'RTO Office, Koramangala', 'Driving License Issue', 12.0, 15.0, 5.0, 14.5),
('4', 'Tahsildar Office, Mysuru Urban', 'Income Certificate', 8.5, 9.0, 2.0, 7.8),
('5', 'Municipal Office, Mangaluru', 'New Water Connection', 22.0, 30.0, 18.0, 28.0),
('6', 'Tahsildar Office, Belagavi Rural', 'Caste Certificate', 19.5, 26.0, 30.0, 29.2),
('7', 'Food & Civil Supplies, Kalaburagi', 'New Ration Card', 45.0, 72.0, 40.0, 62.5);

-- 6. Insert Initial Audit Logs
INSERT INTO audit_logs (log_id, action, user_id) VALUES
(1, 'DATABASE_INITIALIZATION', 1),
(2, 'USER_REGISTRATION', 2),
(3, 'GRIEVANCE_GENERATION', 2);
