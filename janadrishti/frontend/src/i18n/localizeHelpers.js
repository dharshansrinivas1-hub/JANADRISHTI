/**
 * Centralized UI localization helpers for backend status codes, verified department
 * & service display names, and locale-aware date/number formatting.
 */

const STATUS_KEY_MAP = {
  'draft': 'status.draft',
  'submitted': 'status.submitted',
  'submitted_reported': 'status.submitted',
  'acknowledged': 'status.acknowledged',
  'in_progress': 'status.underReview',
  'under review': 'status.underReview',
  'documents_required': 'status.docsRequired',
  'additional documents required': 'status.docsRequired',
  'response received': 'status.responseReceived',
  'resolved': 'status.resolved',
  'escalated': 'status.escalated',
  'closed': 'status.closed',
  'approved': 'status.approved',
  'rejected': 'status.rejected',
  'withdrawn': 'status.withdrawn',
  'first appeal filed': 'status.firstAppealFiled',
  'first_appeal_filed': 'status.firstAppealFiled',
  'delayed': 'status.delayed',
  'unknown': 'status.unknown',
  'status unknown': 'status.unknown',
  'within deadline': 'status.withinDeadline',
  'approaching deadline': 'status.approachingDeadline',
  'deadline exceeded': 'status.overdue',
  'overdue': 'status.overdue',
  'completed': 'status.completed',
  'insufficient information': 'status.insufficientInfo',
  'insufficient_information': 'status.insufficientInfo',
  'citizen_reported': 'status.citizenReported',
  'officially_verified': 'status.officiallyVerified',
  'low risk': 'status.lowRisk',
  'moderate risk': 'status.moderateRisk',
  'elevated risk': 'status.elevatedRisk',
  'high risk': 'status.highRisk',
  'critical review priority': 'status.criticalRisk',
};

const DEPARTMENT_KEY_MAP = {
  'revenue department': 'departments.revenue',
  'revenue': 'departments.revenue',
  'urban development / bbmp': 'departments.urbanBbmp',
  'urban development': 'departments.urbanDevelopment',
  'transport department': 'departments.transport',
  'food & civil supplies': 'departments.foodCivil',
  'social welfare department': 'departments.socialWelfare',
  'rural development & panchayat raj': 'departments.rdpr',
  'police department': 'departments.police',
  'stamps & registration': 'departments.stampsReg',
  'health & family welfare': 'departments.health',
  'public works': 'departments.publicWorks',
  'energy / bescom': 'departments.energy',
  'water supply / bwssb': 'departments.water',
  'education department': 'departments.education',
};

const SERVICE_KEY_MAP = {
  'income certificate': 'servicesList.incomeCert',
  'issue of income certificate': 'servicesList.incomeCert',
  'caste certificate': 'servicesList.casteCert',
  'issue of caste certificate': 'servicesList.casteCert',
  'domicile / residence certificate': 'servicesList.residenceCert',
  'residence certificate': 'servicesList.residenceCert',
  'khata transfer': 'servicesList.khataTransfer',
  'khata extract': 'servicesList.khataExtract',
  'rtc / pahani extract': 'servicesList.rtcPahani',
  'encumbrance certificate (ec)': 'servicesList.encumbranceCert',
  'building plan approval': 'servicesList.buildingPlan',
  'learner driving license': 'servicesList.learnerLicense',
  'new ration card': 'servicesList.rationCard',
  'birth certificate': 'servicesList.birthCert',
  'death certificate': 'servicesList.deathCert',
};

export function localizeStatus(ti, rawStatus) {
  if (!rawStatus) return ti('status.unknown');
  const norm = String(rawStatus).trim().toLowerCase();
  const key = STATUS_KEY_MAP[norm];
  return key ? ti(key) : rawStatus;
}

export function localizeDepartment(ti, deptName, fallback = '') {
  if (!deptName) return fallback;
  const norm = String(deptName).trim().toLowerCase();
  const key = DEPARTMENT_KEY_MAP[norm];
  if (key) {
    const translated = ti(key);
    if (translated && translated !== key) return translated;
  }
  return deptName;
}

export function localizeServiceName(ti, serviceName, serviceNameKn = '', lang = 'en') {
  if (!serviceName) return '';
  if (lang === 'kn' && serviceNameKn) return serviceNameKn;
  const norm = String(serviceName).trim().toLowerCase();
  const key = SERVICE_KEY_MAP[norm];
  if (key) {
    const translated = ti(key);
    if (translated && translated !== key) return translated;
  }
  return serviceName;
}
