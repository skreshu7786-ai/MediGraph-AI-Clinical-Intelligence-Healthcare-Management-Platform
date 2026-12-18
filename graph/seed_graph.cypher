// MediGraph AI Curated Clinical Knowledge Graph (~200 nodes)
// Every relationship stores: source, citation, evidence_level, confidence, mechanism

CREATE CONSTRAINT cond_id IF NOT EXISTS FOR (n:Condition) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT bio_id IF NOT EXISTS FOR (n:Biomarker) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT rf_id IF NOT EXISTS FOR (n:RiskFactor) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT sym_id IF NOT EXISTS FOR (n:Symptom) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT path_id IF NOT EXISTS FOR (n:Pathway) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT guide_id IF NOT EXISTS FOR (n:Guideline) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT mon_id IF NOT EXISTS FOR (n:MonitoringConcept) REQUIRE n.id IS UNIQUE;
CREATE INDEX bio_feature_idx IF NOT EXISTS FOR (n:Biomarker) ON (n.feature_key);
CREATE INDEX rf_feature_idx IF NOT EXISTS FOR (n:RiskFactor) ON (n.feature_key);
CREATE INDEX sym_feature_idx IF NOT EXISTS FOR (n:Symptom) ON (n.feature_key);

// ==================== 1. CONDITIONS (35) ====================
MERGE (:Condition {id:'C01', name:'Coronary Artery Disease', category:'Cardiovascular', icd10_group:'I25', description:'Atherosclerotic narrowing of coronary arteries impairing myocardial perfusion.'});
MERGE (:Condition {id:'C02', name:'Hypertension', category:'Cardiovascular', icd10_group:'I10', description:'Persistently elevated systemic arterial blood pressure.'});
MERGE (:Condition {id:'C03', name:'Type 2 Diabetes Mellitus', category:'Metabolic', icd10_group:'E11', description:'Chronic hyperglycemia driven by insulin resistance and progressive beta-cell dysfunction.'});
MERGE (:Condition {id:'C04', name:'Heart Failure', category:'Cardiovascular', icd10_group:'I50', description:'Clinical syndrome of impaired ventricular filling or ejection.'});
MERGE (:Condition {id:'C05', name:'Atrial Fibrillation', category:'Cardiovascular', icd10_group:'I48', description:'Supraventricular arrhythmia associated with thromboembolic stroke risk.'});
MERGE (:Condition {id:'C06', name:'Chronic Kidney Disease', category:'Renal', icd10_group:'N18', description:'Sustained reduction in eGFR or albuminuria over 3+ months.'});
MERGE (:Condition {id:'C07', name:'Diabetic Nephropathy', category:'Renal', icd10_group:'E11.2', description:'Microvascular glomerular injury secondary to chronic hyperglycemia.'});
MERGE (:Condition {id:'C08', name:'Diabetic Retinopathy', category:'Microvascular', icd10_group:'E11.3', description:'Progressive retinal microvascular damage linked to glycemic exposure.'});
MERGE (:Condition {id:'C09', name:'Peripheral Artery Disease', category:'Cardiovascular', icd10_group:'I73.9', description:'Systemic atherosclerotic obstruction of lower-extremity arteries.'});
MERGE (:Condition {id:'C10', name:'Ischemic Stroke', category:'Cerebrovascular', icd10_group:'I63', description:'Cerebral infarction from atherothrombotic or cardioembolic occlusion.'});
MERGE (:Condition {id:'C11', name:'Metabolic Syndrome', category:'Metabolic', icd10_group:'E88.81', description:'Cluster of central obesity, dyslipidemia, elevated BP, and dysglycemia.'});
MERGE (:Condition {id:'C12', name:'Dyslipidemia', category:'Metabolic', icd10_group:'E78', description:'Abnormal circulating LDL, HDL, or triglyceride lipid fractions.'});
MERGE (:Condition {id:'C13', name:'Obesity', category:'Metabolic', icd10_group:'E66', description:'Excess adiposity elevating cardiometabolic and inflammatory load.'});
MERGE (:Condition {id:'C14', name:'Prediabetes', category:'Metabolic', icd10_group:'R73.03', description:'Intermediate dysglycemia preceding overt Type 2 diabetes.'});
MERGE (:Condition {id:'C15', name:'Hypertriglyceridemia', category:'Metabolic', icd10_group:'E78.1', description:'Elevated fasting serum triglycerides linked to insulin resistance.'});
MERGE (:Condition {id:'C16', name:'Left Ventricular Hypertrophy', category:'Cardiovascular', icd10_group:'I51.7', description:'Myocardial wall thickening secondary to chronic pressure overload.'});
MERGE (:Condition {id:'C17', name:'Stable Angina', category:'Cardiovascular', icd10_group:'I20.9', description:'Reproducible exertional myocardial ischemia relieved by rest.'});
MERGE (:Condition {id:'C18', name:'Acute Myocardial Infarction', category:'Cardiovascular', icd10_group:'I21', description:'Myocardial necrosis due to acute coronary occlusion.'});
MERGE (:Condition {id:'C19', name:'MASLD / Fatty Liver', category:'Metabolic', icd10_group:'K76.0', description:'Metabolic dysfunction-associated steatotic liver disease.'});
MERGE (:Condition {id:'C20', name:'Microalbuminuria', category:'Renal', icd10_group:'R80.9', description:'Early urinary albumin excretion signaling endothelial/renal injury.'});
MERGE (:Condition {id:'C21', name:'Insulin Resistance', category:'Metabolic', icd10_group:'E88.81', description:'Blunted peripheral and hepatic tissue response to insulin.'});
MERGE (:Condition {id:'C22', name:'Endothelial Dysfunction', category:'Vascular', icd10_group:'I99', description:'Impaired nitric oxide-mediated vasodilation and vascular homeostasis.'});
MERGE (:Condition {id:'C23', name:'Systemic Atherosclerosis', category:'Cardiovascular', icd10_group:'I70', description:'Subintimal lipid deposition and chronic arterial plaque remodeling.'});
MERGE (:Condition {id:'C24', name:'Chronic Hyperglycemia', category:'Metabolic', icd10_group:'R73.9', description:'Sustained elevation of circulating plasma glucose.'});
MERGE (:Condition {id:'C25', name:'Orthostatic Hypotension', category:'Autonomic', icd10_group:'I95.1', description:'Postural blood pressure drop linked to autonomic dysfunction.'});
MERGE (:Condition {id:'C26', name:'Obstructive Sleep Apnea', category:'Cardiorespiratory', icd10_group:'G47.33', description:'Intermittent nocturnal hypoxia elevating sympathetic tone and BP.'});
MERGE (:Condition {id:'C27', name:'Diabetic Peripheral Neuropathy', category:'Microvascular', icd10_group:'E11.42', description:'Distal symmetric sensory neuropathy from chronic dysglycemia.'});
MERGE (:Condition {id:'C28', name:'Carotid Artery Stenosis', category:'Cerebrovascular', icd10_group:'I65.2', description:'Extracranial carotid plaque narrowing predisposing to stroke.'});
MERGE (:Condition {id:'C29', name:'Hyperuricemia', category:'Metabolic', icd10_group:'E79.0', description:'Elevated serum uric acid associated with hypertension and CKD.'});
MERGE (:Condition {id:'C30', name:'Cardiomyopathy', category:'Cardiovascular', icd10_group:'I42', description:'Structural or metabolic myocardial disease impairing cardiac output.'});
MERGE (:Condition {id:'C31', name:'Vascular Cognitive Impairment', category:'Cerebrovascular', icd10_group:'F01', description:'Cerebral small-vessel injury associated with chronic hypertension and diabetes.'});
MERGE (:Condition {id:'C32', name:'Silent Myocardial Ischemia', category:'Cardiovascular', icd10_group:'I25.6', description:'Objective ischemic ECG changes without overt chest pain, common in diabetes.'});
MERGE (:Condition {id:'C33', name:'Hypertensive Nephrosclerosis', category:'Renal', icd10_group:'I12', description:'Renal arteriolar remodeling from prolonged elevated blood pressure.'});
MERGE (:Condition {id:'C34', name:'Heart Failure with Preserved EF', category:'Cardiovascular', icd10_group:'I50.3', description:'Diastolic stiffness phenotype driven by obesity, hypertension, and diabetes.'});
MERGE (:Condition {id:'C35', name:'Cardiometabolic Multimorbidity', category:'Systemic', icd10_group:'Z82.4', description:'Co-occurrence of cardiovascular, metabolic, and renal risk syndromes.'});

// ==================== 2. BIOMARKERS (40) ====================
MERGE (:Biomarker {id:'B01', name:'Systolic Blood Pressure', feature_key:'systolic_bp', unit:'mmHg', normal_range:'90-120', direction:'higher_worse'});
MERGE (:Biomarker {id:'B02', name:'Diastolic Blood Pressure', feature_key:'diastolic_bp', unit:'mmHg', normal_range:'60-80', direction:'higher_worse'});
MERGE (:Biomarker {id:'B03', name:'Pulse Pressure', feature_key:'pulse_pressure', unit:'mmHg', normal_range:'30-50', direction:'higher_worse'});
MERGE (:Biomarker {id:'B04', name:'Resting Heart Rate', feature_key:'heart_rate', unit:'bpm', normal_range:'60-90', direction:'higher_worse'});
MERGE (:Biomarker {id:'B05', name:'Fasting Glucose', feature_key:'fasting_glucose', unit:'mg/dL', normal_range:'70-99', direction:'higher_worse'});
MERGE (:Biomarker {id:'B06', name:'HbA1c', feature_key:'hba1c', unit:'%', normal_range:'4.0-5.6', direction:'higher_worse'});
MERGE (:Biomarker {id:'B07', name:'Fasting Insulin', feature_key:'insulin', unit:'uIU/mL', normal_range:'2-25', direction:'higher_worse'});
MERGE (:Biomarker {id:'B08', name:'HOMA-IR', feature_key:'homa_ir', unit:'index', normal_range:'<2.0', direction:'higher_worse'});
MERGE (:Biomarker {id:'B09', name:'Body Mass Index (BMI)', feature_key:'bmi', unit:'kg/m2', normal_range:'18.5-24.9', direction:'higher_worse'});
MERGE (:Biomarker {id:'B10', name:'Waist Circumference', feature_key:'waist_circumference', unit:'cm', normal_range:'<94M/<80F', direction:'higher_worse'});
MERGE (:Biomarker {id:'B11', name:'Total Cholesterol', feature_key:'total_cholesterol', unit:'mg/dL', normal_range:'<200', direction:'higher_worse'});
MERGE (:Biomarker {id:'B12', name:'LDL Cholesterol', feature_key:'ldl_cholesterol', unit:'mg/dL', normal_range:'<100', direction:'higher_worse'});
MERGE (:Biomarker {id:'B13', name:'HDL Cholesterol', feature_key:'hdl_cholesterol', unit:'mg/dL', normal_range:'>45', direction:'lower_worse'});
MERGE (:Biomarker {id:'B14', name:'Non-HDL Cholesterol', feature_key:'non_hdl_cholesterol', unit:'mg/dL', normal_range:'<130', direction:'higher_worse'});
MERGE (:Biomarker {id:'B15', name:'Triglycerides', feature_key:'triglycerides', unit:'mg/dL', normal_range:'<150', direction:'higher_worse'});
MERGE (:Biomarker {id:'B16', name:'Serum Creatinine', feature_key:'creatinine', unit:'mg/dL', normal_range:'0.6-1.2', direction:'higher_worse'});
MERGE (:Biomarker {id:'B17', name:'Estimated GFR (eGFR)', feature_key:'egfr', unit:'mL/min/1.73m2', normal_range:'>=90', direction:'lower_worse'});
MERGE (:Biomarker {id:'B18', name:'Urine Albumin-Creatinine Ratio', feature_key:'uacr', unit:'mg/g', normal_range:'<30', direction:'higher_worse'});
MERGE (:Biomarker {id:'B19', name:'High-Sensitivity CRP', feature_key:'hs_crp', unit:'mg/L', normal_range:'<2.0', direction:'higher_worse'});
MERGE (:Biomarker {id:'B20', name:'NT-proBNP', feature_key:'nt_probnp', unit:'pg/mL', normal_range:'<125', direction:'higher_worse'});
MERGE (:Biomarker {id:'B21', name:'High-Sensitivity Troponin I', feature_key:'troponin_i', unit:'ng/L', normal_range:'<14', direction:'higher_worse'});
MERGE (:Biomarker {id:'B22', name:'Lipoprotein(a)', feature_key:'lpa', unit:'nmol/L', normal_range:'<75', direction:'higher_worse'});
MERGE (:Biomarker {id:'B23', name:'Apolipoprotein B', feature_key:'apob', unit:'mg/dL', normal_range:'<90', direction:'higher_worse'});
MERGE (:Biomarker {id:'B24', name:'ST-Segment Depression', feature_key:'st_depression', unit:'mm', normal_range:'0.0-0.5', direction:'higher_worse'});
MERGE (:Biomarker {id:'B25', name:'Systolic BP Slope', feature_key:'systolic_bp_slope', unit:'mmHg/visit', normal_range:'-1.5 to 1.5', direction:'higher_worse'});
MERGE (:Biomarker {id:'B26', name:'Fasting Glucose Slope', feature_key:'fasting_glucose_slope', unit:'mg/dL/visit', normal_range:'-2 to 2', direction:'higher_worse'});
MERGE (:Biomarker {id:'B27', name:'HbA1c Slope', feature_key:'hba1c_slope', unit:'%/visit', normal_range:'-0.1 to 0.1', direction:'higher_worse'});
MERGE (:Biomarker {id:'B28', name:'LDL Cholesterol Slope', feature_key:'ldl_cholesterol_slope', unit:'mg/dL/visit', normal_range:'-3 to 3', direction:'higher_worse'});
MERGE (:Biomarker {id:'B29', name:'BMI Slope', feature_key:'bmi_slope', unit:'kg/m2/visit', normal_range:'-0.2 to 0.2', direction:'higher_worse'});
MERGE (:Biomarker {id:'B30', name:'Systolic BP Variability', feature_key:'systolic_bp_std', unit:'mmHg', normal_range:'<8', direction:'higher_worse'});
MERGE (:Biomarker {id:'B31', name:'Coronary Artery Calcium Score', feature_key:'cac_score', unit:'Agatston', normal_range:'0', direction:'higher_worse'});
MERGE (:Biomarker {id:'B32', name:'Ankle-Brachial Index', feature_key:'abi', unit:'ratio', normal_range:'1.0-1.4', direction:'lower_worse'});
MERGE (:Biomarker {id:'B33', name:'Serum Uric Acid', feature_key:'uric_acid', unit:'mg/dL', normal_range:'3.5-7.0', direction:'higher_worse'});
MERGE (:Biomarker {id:'B34', name:'Alanine Aminotransferase (ALT)', feature_key:'alt', unit:'U/L', normal_range:'7-40', direction:'higher_worse'});
MERGE (:Biomarker {id:'B35', name:'Fibrinogen', feature_key:'fibrinogen', unit:'mg/dL', normal_range:'200-400', direction:'higher_worse'});
MERGE (:Biomarker {id:'B36', name:'Homocysteine', feature_key:'homocysteine', unit:'umol/L', normal_range:'5-15', direction:'higher_worse'});
MERGE (:Biomarker {id:'B37', name:'Serum Potassium', feature_key:'potassium', unit:'mEq/L', normal_range:'3.5-5.0', direction:'abnormal'});
MERGE (:Biomarker {id:'B38', name:'Mean Arterial Pressure', feature_key:'map', unit:'mmHg', normal_range:'70-100', direction:'higher_worse'});
MERGE (:Biomarker {id:'B39', name:'Heart Rate Variability', feature_key:'hrv', unit:'ms', normal_range:'>40', direction:'lower_worse'});
MERGE (:Biomarker {id:'B40', name:'Peak Exercise Heart Rate', feature_key:'max_hr', unit:'bpm', normal_range:'age-predicted', direction:'lower_worse'});

// ==================== 3. RISK FACTORS (30) ====================
MERGE (:RiskFactor {id:'R01', name:'Advanced Age', feature_key:'age', modifiable:false, description:'Cumulative vascular stiffening and beta-cell aging.'});
MERGE (:RiskFactor {id:'R02', name:'Biological Male Sex', feature_key:'sex', modifiable:false, description:'Earlier baseline onset of atherosclerotic cardiovascular risk.'});
MERGE (:RiskFactor {id:'R03', name:'Current Tobacco Smoking', feature_key:'smoking_status', modifiable:true, description:'Accelerates endothelial injury, thrombosis, and insulin resistance.'});
MERGE (:RiskFactor {id:'R04', name:'Former Tobacco Smoking', feature_key:'smoking_status', modifiable:false, description:'Residual vascular risk decreasing over years post-cessation.'});
MERGE (:RiskFactor {id:'R05', name:'Family History of Premature CVD', feature_key:'family_history_cvd', modifiable:false, description:'Heritable lipid, vascular, and prothrombotic predisposition.'});
MERGE (:RiskFactor {id:'R06', name:'Family History of Type 2 Diabetes', feature_key:'family_history_diabetes', modifiable:false, description:'Polygenic beta-cell vulnerability and insulin resistance.'});
MERGE (:RiskFactor {id:'R07', name:'Prior Pregnancies / Gestational Metabolic Load', feature_key:'pregnancies', modifiable:false, description:'Multiparity and gestational dysglycemia increase later metabolic risk.'});
MERGE (:RiskFactor {id:'R08', name:'Sedentary Lifestyle', feature_key:'sedentary', modifiable:true, description:'Reduced skeletal muscle GLUT4 translocation and cardiorespiratory fitness.'});
MERGE (:RiskFactor {id:'R09', name:'High Dietary Sodium Intake', feature_key:'high_sodium', modifiable:true, description:'Expands extracellular volume and amplifies arterial pressure.'});
MERGE (:RiskFactor {id:'R10', name:'High Saturated Fat Intake', feature_key:'high_sat_fat', modifiable:true, description:'Downregulates hepatic LDL receptors raising atherogenic ApoB particles.'});
MERGE (:RiskFactor {id:'R11', name:'Excess Refined Carbohydrate Intake', feature_key:'high_sugar', modifiable:true, description:'Drives postprandial glycemic spikes and hepatic lipogenesis.'});
MERGE (:RiskFactor {id:'R12', name:'Chronic Psychological Stress', feature_key:'chronic_stress', modifiable:true, description:'Sustained cortisol and sympathetic catecholamine elevation.'});
MERGE (:RiskFactor {id:'R13', name:'Visceral Adiposity', feature_key:'bmi', modifiable:true, description:'Secretion of pro-inflammatory adipokines and free fatty acids.'});
MERGE (:RiskFactor {id:'R14', name:'Chronic Sleep Deprivation', feature_key:'sleep_deprivation', modifiable:true, description:'Impairs insulin sensitivity and nocturnal blood pressure dipping.'});
MERGE (:RiskFactor {id:'R15', name:'Heavy Alcohol Consumption', feature_key:'alcohol', modifiable:true, description:'Elevates triglycerides, blood pressure, and hepatic steatosis.'});
MERGE (:RiskFactor {id:'R16', name:'Postmenopausal Transition', feature_key:'postmenopause', modifiable:false, description:'Estrogen decline shifts lipid profile and arterial compliance.'});
MERGE (:RiskFactor {id:'R17', name:'Prior Gestational Diabetes', feature_key:'gdm_history', modifiable:false, description:'Strong lifetime predictor of Type 2 diabetes and endothelial risk.'});
MERGE (:RiskFactor {id:'R18', name:'Polycystic Ovary Syndrome', feature_key:'pcos', modifiable:false, description:'Hyperandrogenic insulin resistance phenotype.'});
MERGE (:RiskFactor {id:'R19', name:'Long-Term Glucocorticoid Exposure', feature_key:'steroids', modifiable:true, description:'Induces hepatic gluconeogenesis and fluid retention.'});
MERGE (:RiskFactor {id:'R20', name:'Fine Particulate Air Pollution', feature_key:'pm25', modifiable:true, description:'Triggers systemic oxidative stress and vascular inflammation.'});
MERGE (:RiskFactor {id:'R21', name:'Medication Non-Adherence', feature_key:'non_adherence', modifiable:true, description:'Leads to uncontrolled visit-to-visit BP and glycemic variability.'});
MERGE (:RiskFactor {id:'R22', name:'Circadian / Shift Work Disruption', feature_key:'shift_work', modifiable:true, description:'Misaligns metabolic circadian clocks and postprandial glucose handling.'});
MERGE (:RiskFactor {id:'R23', name:'Elevated Visit-to-Visit BP Variability', feature_key:'systolic_bp_std', modifiable:true, description:'Independent predictor of stroke and microvascular remodeling.'});
MERGE (:RiskFactor {id:'R24', name:'Positive Systolic BP Trajectory', feature_key:'systolic_bp_slope', modifiable:true, description:'Progressive upward BP drift across longitudinal visits.'});
MERGE (:RiskFactor {id:'R25', name:'Positive Glycemic Trajectory', feature_key:'fasting_glucose_slope', modifiable:true, description:'Progressive upward glucose/HbA1c drift across visits.'});
MERGE (:RiskFactor {id:'R26', name:'Multi-Indicator Deterioration Pattern', feature_key:'early_warning', modifiable:true, description:'Three or more cardiometabolic markers worsening simultaneously.'});
MERGE (:RiskFactor {id:'R27', name:'Social Determinants / Care Access Barriers', feature_key:'sdoh', modifiable:true, description:'Limits preventive follow-up, medication access, and nutrition options.'});
MERGE (:RiskFactor {id:'R28', name:'Long Diabetes Duration', feature_key:'dm_duration', modifiable:false, description:'Cumulative microvascular and macrovascular glycation exposure.'});
MERGE (:RiskFactor {id:'R29', name:'Nocturnal Non-Dipping Blood Pressure', feature_key:'nocturnal_bp', modifiable:true, description:'Associated with target-organ hypertrophy and renal injury.'});
MERGE (:RiskFactor {id:'R30', name:'Low Cardiorespiratory Fitness', feature_key:'low_fitness', modifiable:true, description:'Strongly linked to all-cause and cardiovascular mortality.'});

// ==================== 4. SYMPTOMS (25) ====================
MERGE (:Symptom {id:'S01', name:'Typical Exertional Angina', feature_key:'chest_pain_type', acuity:'High', description:'Substernal chest pressure provoked by exertion and relieved by rest.'});
MERGE (:Symptom {id:'S02', name:'Atypical Chest Discomfort', feature_key:'chest_pain_type', acuity:'Moderate', description:'Non-classic thoracic discomfort requiring ischemic risk correlation.'});
MERGE (:Symptom {id:'S03', name:'Exercise-Induced Angina', feature_key:'exercise_angina', acuity:'High', description:'Reproducible anginal chest symptoms during physical stress.'});
MERGE (:Symptom {id:'S04', name:'Dyspnea on Exertion', feature_key:'dyspnea', acuity:'High', description:'Shortness of breath during routine physical effort.'});
MERGE (:Symptom {id:'S05', name:'Orthopnea', feature_key:'orthopnea', acuity:'High', description:'Recumbent dyspnea suggesting elevated left-sided filling pressures.'});
MERGE (:Symptom {id:'S06', name:'Lower Extremity Edema', feature_key:'edema', acuity:'Moderate', description:'Bilateral ankle swelling from venous congestion or renal sodium retention.'});
MERGE (:Symptom {id:'S07', name:'Palpitations', feature_key:'palpitations', acuity:'Moderate', description:'Awareness of rapid, irregular, or forceful heartbeats.'});
MERGE (:Symptom {id:'S08', name:'Polyuria', feature_key:'polyuria', acuity:'Moderate', description:'Excessive urination driven by osmotic glycosuria.'});
MERGE (:Symptom {id:'S09', name:'Polydipsia', feature_key:'polydipsia', acuity:'Moderate', description:'Increased thirst compensating for hyperosmolar fluid loss.'});
MERGE (:Symptom {id:'S10', name:'Unexplained Fatigue', feature_key:'fatigue', acuity:'Low', description:'Chronic tiredness linked to dysglycemia, anemia, or reduced cardiac reserve.'});
MERGE (:Symptom {id:'S11', name:'Blurred Vision', feature_key:'blurred_vision', acuity:'Moderate', description:'Osmotic lens swelling or microvascular retinal changes.'});
MERGE (:Symptom {id:'S12', name:'Distal Paresthesia', feature_key:'paresthesia', acuity:'Moderate', description:'Stocking-glove numbness or tingling in feet/hands.'});
MERGE (:Symptom {id:'S13', name:'Intermittent Claudication', feature_key:'claudication', acuity:'Moderate', description:'Exertional calf cramping relieved by rest in PAD.'});
MERGE (:Symptom {id:'S14', name:'Dizziness / Presyncope', feature_key:'dizziness', acuity:'Moderate', description:'Transient cerebral hypoperfusion from arrhythmia or hypotension.'});
MERGE (:Symptom {id:'S15', name:'Nocturia', feature_key:'nocturia', acuity:'Low', description:'Frequent nighttime urination from osmotic load or fluid mobilization.'});
MERGE (:Symptom {id:'S16', name:'Exertional Diaphoresis', feature_key:'diaphoresis', acuity:'High', description:'Autonomic sweating accompanying myocardial ischemia.'});
MERGE (:Symptom {id:'S17', name:'Jaw or Left Arm Radiation', feature_key:'pain_radiation', acuity:'High', description:'Classic referred ischemic pain distribution.'});
MERGE (:Symptom {id:'S18', name:'Paroxysmal Nocturnal Dyspnea', feature_key:'pnd', acuity:'High', description:'Sudden nocturnal breathlessness from pulmonary venous congestion.'});
MERGE (:Symptom {id:'S19', name:'Slow-Healing Foot Wounds', feature_key:'slow_wounds', acuity:'High', description:'Impaired microvascular perfusion and neuropathic tissue breakdown.'});
MERGE (:Symptom {id:'S20', name:'Syncope', feature_key:'syncope', acuity:'High', description:'Transient loss of consciousness requiring urgent cardiac/neurologic workup.'});
MERGE (:Symptom {id:'S21', name:'Episodic Tachycardia', feature_key:'tachycardia', acuity:'Moderate', description:'Resting or minimal-exertion heart rate surges.'});
MERGE (:Symptom {id:'S22', name:'Progressive Weight Gain', feature_key:'weight_gain', acuity:'Low', description:'Adiposity accumulation or acute fluid retention.'});
MERGE (:Symptom {id:'S23', name:'Acanthosis Nigricans', feature_key:'acanthosis', acuity:'Low', description:'Hyperkeratotic skin folds reflecting severe hyperinsulinemia.'});
MERGE (:Symptom {id:'S24', name:'Reduced Exercise Tolerance', feature_key:'exercise_intolerance', acuity:'Moderate', description:'Declining functional capacity across visits.'});
MERGE (:Symptom {id:'S25', name:'Daytime Somnolence', feature_key:'somnolence', acuity:'Low', description:'Excessive daytime sleepiness associated with OSA and metabolic load.'});

// ==================== 5. PATHWAYS (25) ====================
MERGE (:Pathway {id:'P01', name:'Renin-Angiotensin-Aldosterone Activation', system:'Cardiorenal', description:'Vasoconstriction and sodium retention driving hypertension and remodeling.'});
MERGE (:Pathway {id:'P02', name:'Chronic Vascular Inflammation', system:'Vascular', description:'Cytokine-mediated leukocyte recruitment into arterial intima.'});
MERGE (:Pathway {id:'P03', name:'Oxidative Stress & ROS Generation', system:'Cellular', description:'Reactive oxygen species oxidizing LDL and quenching nitric oxide.'});
MERGE (:Pathway {id:'P04', name:'Macrophage Foam Cell Formation', system:'Vascular', description:'Uptake of oxidized ApoB lipoproteins initiating fatty streaks.'});
MERGE (:Pathway {id:'P05', name:'Fibrous Cap Thinning & Plaque Vulnerability', system:'Vascular', description:'Matrix metalloproteinase degradation predisposing to thrombosis.'});
MERGE (:Pathway {id:'P06', name:'Pancreatic Beta-Cell Exhaustion', system:'Endocrine', description:'Glucotoxicity and lipotoxicity reducing insulin secretory reserve.'});
MERGE (:Pathway {id:'P07', name:'Hepatic Insulin Resistance', system:'Metabolic', description:'Unchecked gluconeogenesis elevating fasting plasma glucose.'});
MERGE (:Pathway {id:'P08', name:'Impaired Skeletal Muscle Glucose Uptake', system:'Metabolic', description:'Defective insulin signaling reducing peripheral glucose disposal.'});
MERGE (:Pathway {id:'P09', name:'Advanced Glycation End-Products (AGEs)', system:'Microvascular', description:'Non-enzymatic protein cross-linking stiffening vessels and glomeruli.'});
MERGE (:Pathway {id:'P10', name:'Glomerular Hyperfiltration Injury', system:'Renal', description:'Intraglomerular hypertension accelerating albuminuria and nephron loss.'});
MERGE (:Pathway {id:'P11', name:'Sympathetic Nervous System Overactivity', system:'Autonomic', description:'Elevated heart rate, vascular resistance, and arrhythmic substrate.'});
MERGE (:Pathway {id:'P12', name:'Arterial Stiffness Progression', system:'Vascular', description:'Elastin fragmentation widening pulse pressure and systolic load.'});
MERGE (:Pathway {id:'P13', name:'Endothelial Nitric Oxide Depletion', system:'Vascular', description:'Loss of vasodilatory and anti-platelet endothelial signaling.'});
MERGE (:Pathway {id:'P14', name:'Hypercoagulable & Platelet Activation', system:'Hematologic', description:'Increased fibrinogen and platelet reactivity promoting thrombosis.'});
MERGE (:Pathway {id:'P15', name:'Ectopic Lipotoxicity', system:'Metabolic', description:'Free fatty acid accumulation impairing myocardial and hepatic signaling.'});
MERGE (:Pathway {id:'P16', name:'Microvascular Rarefaction', system:'Microvascular', description:'Capillary dropout impairing retinal, renal, and myocardial perfusion.'});
MERGE (:Pathway {id:'P17', name:'Myocardial Interstitial Fibrosis', system:'Cardiac', description:'Collagen deposition reducing ventricular compliance (HFpEF).'});
MERGE (:Pathway {id:'P18', name:'Cardiac Autonomic Neuropathy', system:'Autonomic', description:'Vagal withdrawal lowering HRV and masking ischemic pain.'});
MERGE (:Pathway {id:'P19', name:'Pro-Inflammatory Adipokine Shift', system:'Metabolic', description:'Elevated TNF-alpha/IL-6 and reduced adiponectin in visceral obesity.'});
MERGE (:Pathway {id:'P20', name:'Hepatic De Novo Lipogenesis', system:'Metabolic', description:'Hyperinsulinemia driving VLDL triglyceride overproduction.'});
MERGE (:Pathway {id:'P21', name:'Baroreceptor Reflex Blunting', system:'Autonomic', description:'Impaired blood pressure buffering increasing BP variability.'});
MERGE (:Pathway {id:'P22', name:'Renal Sodium Retention', system:'Renal', description:'Hyperinsulinemia and aldosterone promoting volume expansion.'});
MERGE (:Pathway {id:'P23', name:'Vascular Smooth Muscle Proliferation', system:'Vascular', description:'Medial hypertrophy narrowing resistance arterioles.'});
MERGE (:Pathway {id:'P24', name:'Mitochondrial Bioenergetic Dysfunction', system:'Cellular', description:'Impaired fatty-acid oxidation amplifying ROS and insulin resistance.'});
MERGE (:Pathway {id:'P25', name:'Atrial Structural Remodeling', system:'Cardiac', description:'Left atrial stretch and fibrosis creating atrial fibrillation substrate.'});

// ==================== 6. GUIDELINES (20) ====================
MERGE (:Guideline {id:'G01', name:'ACC/AHA Guideline for High Blood Pressure', organization:'ACC/AHA', year:2017, url:'https://www.ahajournals.org/'});
MERGE (:Guideline {id:'G02', name:'ACC/AHA Primary Prevention of CVD Guideline', organization:'ACC/AHA', year:2019, url:'https://www.ahajournals.org/'});
MERGE (:Guideline {id:'G03', name:'ADA Standards of Care in Diabetes', organization:'American Diabetes Association', year:2025, url:'https://diabetesjournals.org/'});
MERGE (:Guideline {id:'G04', name:'ESC/EAS Dyslipidemia Management Guidelines', organization:'ESC/EAS', year:2019, url:'https://academic.oup.com/eurheartj'});
MERGE (:Guideline {id:'G05', name:'KDIGO CKD Evaluation and Management Guideline', organization:'KDIGO', year:2024, url:'https://kdigo.org/'});
MERGE (:Guideline {id:'G06', name:'Framingham Heart Study Multivariable Risk Framework', organization:'NHLBI', year:2008, url:'https://framinghamheartstudy.org/'});
MERGE (:Guideline {id:'G07', name:'ESC Chronic Coronary Syndromes Guidelines', organization:'ESC', year:2024, url:'https://academic.oup.com/eurheartj'});
MERGE (:Guideline {id:'G08', name:'USPSTF Statin Use for Primary Prevention', organization:'USPSTF', year:2022, url:'https://www.uspreventiveservicestaskforce.org/'});
MERGE (:Guideline {id:'G09', name:'USPSTF Screening for Prediabetes and T2DM', organization:'USPSTF', year:2021, url:'https://www.uspreventiveservicestaskforce.org/'});
MERGE (:Guideline {id:'G10', name:'AHA Lifes Essential 8 Cardiovascular Health', organization:'AHA', year:2022, url:'https://www.heart.org/'});
MERGE (:Guideline {id:'G11', name:'SPRINT Intensive Blood Pressure Trial', organization:'NHLBI', year:2015, url:'https://www.nejm.org/'});
MERGE (:Guideline {id:'G12', name:'UKPDS Glycemic Legacy Cohort Study', organization:'UKPDS', year:2008, url:'https://www.nejm.org/'});
MERGE (:Guideline {id:'G13', name:'INTERHEART Global Myocardial Infarction Study', organization:'PHRI', year:2004, url:'https://www.thelancet.com/'});
MERGE (:Guideline {id:'G14', name:'AHA/ACC/HFSA Heart Failure Guideline', organization:'AHA/ACC/HFSA', year:2022, url:'https://www.ahajournals.org/'});
MERGE (:Guideline {id:'G15', name:'ESC Atrial Fibrillation Management Guidelines', organization:'ESC', year:2024, url:'https://academic.oup.com/eurheartj'});
MERGE (:Guideline {id:'G16', name:'ACC/AHA Peripheral Artery Disease Guideline', organization:'ACC/AHA', year:2024, url:'https://www.ahajournals.org/'});
MERGE (:Guideline {id:'G17', name:'MESA Coronary Artery Calcium Evidence', organization:'NHLBI', year:2018, url:'https://www.mesa-nhlbi.org/'});
MERGE (:Guideline {id:'G18', name:'DCCT/EDIC Microvascular Complications Study', organization:'NIDDK', year:2016, url:'https://www.nejm.org/'});
MERGE (:Guideline {id:'G19', name:'AASLD MASLD Practice Guidance', organization:'AASLD', year:2023, url:'https://journals.lww.com/hep'});
MERGE (:Guideline {id:'G20', name:'AHA/ASA Primary Prevention of Stroke', organization:'AHA/ASA', year:2024, url:'https://www.ahajournals.org/'});

// ==================== 7. MONITORING CONCEPTS (25) ====================
MERGE (:MonitoringConcept {id:'M01', name:'Out-of-Office / Ambulatory BP Monitoring', domain:'Cardiovascular', cadence:'2-4 weeks', description:'Confirms sustained hypertension and nocturnal dipping patterns.'});
MERGE (:MonitoringConcept {id:'M02', name:'Serial HbA1c Trending', domain:'Metabolic', cadence:'Every 3-6 months', description:'Tracks 90-day glycemic trajectory across clinic visits.'});
MERGE (:MonitoringConcept {id:'M03', name:'Fasting Lipid Panel Surveillance', domain:'Cardiovascular', cadence:'Every 3-12 months', description:'Monitors LDL-C, HDL-C, non-HDL, and triglyceride shifts.'});
MERGE (:MonitoringConcept {id:'M04', name:'Urine Albumin-to-Creatinine Screening', domain:'Renal', cadence:'Annual', description:'Detects early glomerular endothelial permeability.'});
MERGE (:MonitoringConcept {id:'M05', name:'eGFR & Serum Creatinine Trending', domain:'Renal', cadence:'Every 6-12 months', description:'Tracks longitudinal renal filtration trajectory.'});
MERGE (:MonitoringConcept {id:'M06', name:'12-Lead Resting ECG Review', domain:'Cardiovascular', cadence:'As clinically indicated', description:'Screens for LVH, conduction delay, silent ischemia, or AF.'});
MERGE (:MonitoringConcept {id:'M07', name:'Functional Stress Testing Evaluation', domain:'Cardiovascular', cadence:'Symptom-guided', description:'Assesses inducible ischemia in patients with exertional chest symptoms.'});
MERGE (:MonitoringConcept {id:'M08', name:'Dietary Pattern & Sodium Assessment', domain:'Preventive', cadence:'Each outpatient visit', description:'Evaluates sodium, saturated fat, and refined carbohydrate intake.'});
MERGE (:MonitoringConcept {id:'M09', name:'Structured Physical Activity Review', domain:'Preventive', cadence:'Each outpatient visit', description:'Assesses weekly aerobic and resistance activity levels.'});
MERGE (:MonitoringConcept {id:'M10', name:'Tobacco Cessation Counseling Review', domain:'Preventive', cadence:'Each outpatient visit', description:'Supports evidence-based smoking cessation discussions.'});
MERGE (:MonitoringConcept {id:'M11', name:'Medication Adherence & Reconciliation', domain:'Safety', cadence:'Each outpatient visit', description:'Identifies missed doses or tolerance barriers explaining BP/lab variability.'});
MERGE (:MonitoringConcept {id:'M12', name:'Home Blood Pressure Log Review', domain:'Cardiovascular', cadence:'Monthly', description:'Captures home morning/evening readings to assess variability.'});
MERGE (:MonitoringConcept {id:'M13', name:'Glycemic Pattern / CGM Review', domain:'Metabolic', cadence:'Quarterly', description:'Evaluates fasting vs postprandial glucose excursions.'});
MERGE (:MonitoringConcept {id:'M14', name:'Dilated Retinal Examination Referral', domain:'Microvascular', cadence:'Annual', description:'Screens for early diabetic or hypertensive retinopathy.'});
MERGE (:MonitoringConcept {id:'M15', name:'Comprehensive Monofilament Foot Exam', domain:'Microvascular', cadence:'Annual', description:'Screens for peripheral neuropathy and ulcer risk.'});
MERGE (:MonitoringConcept {id:'M16', name:'Longitudinal Risk Re-Stratification', domain:'Decision Support', cadence:'Each visit', description:'Updates multivariable risk using latest visit slopes and labs.'});
MERGE (:MonitoringConcept {id:'M17', name:'Sleep Apnea Screening Questionnaire', domain:'Cardiorespiratory', cadence:'When resistant HTN/obesity', description:'Screens for OSA in patients with fatigue or refractory BP.'});
MERGE (:MonitoringConcept {id:'M18', name:'Weight & Waist Trajectory Review', domain:'Metabolic', cadence:'Each outpatient visit', description:'Monitors central adiposity trends across visits.'});
MERGE (:MonitoringConcept {id:'M19', name:'Orthostatic Vitals Assessment', domain:'Autonomic', cadence:'As indicated', description:'Checks supine-to-standing BP change in older or diabetic adults.'});
MERGE (:MonitoringConcept {id:'M20', name:'Hepatic Panel & Fibrosis Risk Review', domain:'Metabolic', cadence:'Annual if MASLD risk', description:'Tracks ALT/AST and non-invasive steatosis indices.'});
MERGE (:MonitoringConcept {id:'M21', name:'Ankle-Brachial Index Evaluation', domain:'Vascular', cadence:'When claudication/high risk', description:'Non-invasive screen for peripheral arterial narrowing.'});
MERGE (:MonitoringConcept {id:'M22', name:'Natriuretic Peptide & Echo Review', domain:'Cardiovascular', cadence:'When dyspnea/edema', description:'Evaluates structural heart disease or HFpEF.'});
MERGE (:MonitoringConcept {id:'M23', name:'Multi-Indicator Deterioration Review', domain:'Decision Support', cadence:'Triggered by >=3 worsening markers', description:'Prompts clinician chart review when multi-system slopes worsen.'});
MERGE (:MonitoringConcept {id:'M24', name:'Data Quality & Repeat Lab Verification', domain:'Safety', cadence:'Triggered by reliability < 50', description:'Verifies anomalous or contradictory vitals before clinical interpretation.'});
MERGE (:MonitoringConcept {id:'M25', name:'Shared Decision-Making Discussion', domain:'Clinical Care', cadence:'Each risk review', description:'Clinician and patient review personalized risk drivers and preferences.'});

// ==================== 8. EVIDENCE-LINKED RELATIONSHIPS ====================
// Biomarker -> Condition (INDICATES)
MATCH (b:Biomarker {id:'B01'}), (c:Condition {id:'C02'})
MERGE (b)-[:INDICATES {source:'ACC/AHA 2017', citation:'Whelton PK et al., Hypertension 2018;71:e13-e115', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Sustained SBP >=130 mmHg defines Stage 1+ hypertension and elevates vascular afterload.'}]->(c);

MATCH (b:Biomarker {id:'B02'}), (c:Condition {id:'C02'})
MERGE (b)-[:INDICATES {source:'ACC/AHA 2017', citation:'Whelton PK et al., Hypertension 2018;71:e13-e115', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Elevated DBP reflects increased peripheral arteriolar resistance.'}]->(c);

MATCH (b:Biomarker {id:'B01'}), (c:Condition {id:'C01'})
MERGE (b)-[:INDICATES {source:'Framingham Heart Study', citation:'D Agostino RB et al., Circulation 2008;117:743-753', evidence_level:'Observational Cohort', confidence:0.95, mechanism:'Systolic pressure elevation accelerates coronary endothelial shear injury and plaque progression.'}]->(c);

MATCH (b:Biomarker {id:'B05'}), (c:Condition {id:'C03'})
MERGE (b)-[:INDICATES {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'Fasting plasma glucose >=126 mg/dL on confirmatory testing establishes diabetes.'}]->(c);

MATCH (b:Biomarker {id:'B05'}), (c:Condition {id:'C14'})
MERGE (b)-[:INDICATES {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Fasting glucose 100-125 mg/dL defines impaired fasting glucose / prediabetes.'}]->(c);

MATCH (b:Biomarker {id:'B06'}), (c:Condition {id:'C03'})
MERGE (b)-[:INDICATES {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'HbA1c >=6.5% reflects chronic 3-month glycemic exposure meeting diabetes criteria.'}]->(c);

MATCH (b:Biomarker {id:'B06'}), (c:Condition {id:'C14'})
MERGE (b)-[:INDICATES {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'HbA1c 5.7-6.4% identifies heightened progression risk toward T2DM.'}]->(c);

MATCH (b:Biomarker {id:'B07'}), (c:Condition {id:'C21'})
MERGE (b)-[:INDICATES {source:'NIDDK / Metabolic Consensus', citation:'Reaven GM, Diabetes 1988;37:1595-1607', evidence_level:'Observational Cohort', confidence:0.91, mechanism:'Compensatory hyperinsulinemia indicates peripheral insulin resistance.'}]->(c);

MATCH (b:Biomarker {id:'B09'}), (c:Condition {id:'C13'})
MERGE (b)-[:INDICATES {source:'WHO / AHA', citation:'Jensen MD et al., Circulation 2014;129:S102-S138', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'BMI >=30 kg/m2 classifies obesity (overweight >=25) elevating metabolic strain.'}]->(c);

MATCH (b:Biomarker {id:'B12'}), (c:Condition {id:'C12'})
MERGE (b)-[:INDICATES {source:'ESC/EAS 2019', citation:'Mach F et al., Eur Heart J 2020;41:111-188', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Elevated ApoB-containing LDL particles directly drive atherogenesis.'}]->(c);

MATCH (b:Biomarker {id:'B12'}), (c:Condition {id:'C23'})
MERGE (b)-[:INDICATES {source:'ESC/EAS 2019', citation:'Ference BA et al., Eur Heart J 2017;38:2459-2472', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Cumulative LDL-C exposure causally promotes arterial intimal plaque retention.'}]->(c);

MATCH (b:Biomarker {id:'B13'}), (c:Condition {id:'C11'})
MERGE (b)-[:INDICATES {source:'ATP III / AHA', citation:'Grundy SM et al., Circulation 2005;112:2735-2752', evidence_level:'Class I / Level A', confidence:0.92, mechanism:'Low HDL-C (<40 M / <50 F mg/dL) is a core criterion of metabolic syndrome.'}]->(c);

MATCH (b:Biomarker {id:'B15'}), (c:Condition {id:'C15'})
MERGE (b)-[:INDICATES {source:'ACC/AHA Cholesterol 2018', citation:'Grundy SM et al., JACC 2019;73:e285-e350', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Fasting triglycerides >=150 mg/dL mark triglyceride-rich remnant lipoproteins.'}]->(c);

MATCH (b:Biomarker {id:'B16'}), (c:Condition {id:'C06'})
MERGE (b)-[:INDICATES {source:'KDIGO 2024', citation:'KDIGO CKD Work Group, Kidney Int 2024;105:S117-S314', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Elevated serum creatinine lowers eGFR indicating reduced nephron filtration.'}]->(c);

MATCH (b:Biomarker {id:'B24'}), (c:Condition {id:'C01'})
MERGE (b)-[:INDICATES {source:'ESC Chronic Coronary 2024', citation:'Vrints C et al., Eur Heart J 2024;45:3415-3537', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Exercise or resting ST-segment depression indicates subendocardial myocardial ischemia.'}]->(c);

MATCH (b:Biomarker {id:'B24'}), (c:Condition {id:'C32'})
MERGE (b)-[:INDICATES {source:'ESC / ACC', citation:'Cohn PF et al., Circulation 2003;108:1263-1277', evidence_level:'Class IIa / Level B', confidence:0.89, mechanism:'Objective ST depression without angina occurs frequently in diabetic autonomic neuropathy.'}]->(c);

MATCH (b:Biomarker {id:'B04'}), (c:Condition {id:'C04'})
MERGE (b)-[:INDICATES {source:'ESC / SHIFT Trial', citation:'Bohm M et al., Lancet 2010;376:886-894', evidence_level:'Observational Cohort', confidence:0.86, mechanism:'Elevated resting heart rate reflects heightened sympathetic drive and worse HF prognosis.'}]->(c);

MATCH (b:Biomarker {id:'B25'}), (c:Condition {id:'C02'})
MERGE (b)-[:INDICATES {source:'SPRINT / Longitudinal BP', citation:'Rothwell PM et al., Lancet 2010;375:895-905', evidence_level:'Observational Cohort', confidence:0.88, mechanism:'Positive visit-to-visit systolic BP slope signals emerging loss of pressure control.'}]->(c);

MATCH (b:Biomarker {id:'B26'}), (c:Condition {id:'C14'})
MERGE (b)-[:INDICATES {source:'ADA / Whitehall II', citation:'Tabak AG et al., Lancet 2009;373:2215-2221', evidence_level:'Observational Cohort', confidence:0.90, mechanism:'Rising fasting glucose trajectory precedes clinical diabetes diagnosis by years.'}]->(c);

MATCH (b:Biomarker {id:'B27'}), (c:Condition {id:'C03'})
MERGE (b)-[:INDICATES {source:'UKPDS 80', citation:'Holman RR et al., NEJM 2008;359:1577-1589', evidence_level:'Class I / Level A', confidence:0.93, mechanism:'Upward HbA1c slope correlates with progressive beta-cell decline and microvascular risk.'}]->(c);

MATCH (b:Biomarker {id:'B28'}), (c:Condition {id:'C23'})
MERGE (b)-[:INDICATES {source:'CTT Collaboration', citation:'Baigent C et al., Lancet 2010;376:1670-1681', evidence_level:'Class I / Level A', confidence:0.91, mechanism:'Rising LDL-C trajectory increases cumulative plaque lipid burden.'}]->(c);

MATCH (b:Biomarker {id:'B29'}), (c:Condition {id:'C11'})
MERGE (b)-[:INDICATES {source:'AHA Life Essential 8', citation:'Lloyd-Jones DM et al., Circulation 2022;146:e18-e43', evidence_level:'Observational Cohort', confidence:0.88, mechanism:'Positive BMI slope worsens visceral insulin resistance and blood pressure.'}]->(c);

MATCH (b:Biomarker {id:'B30'}), (c:Condition {id:'C10'})
MERGE (b)-[:INDICATES {source:'ASCOT-BPLA', citation:'Rothwell PM et al., Lancet 2010;375:895-905', evidence_level:'Observational Cohort', confidence:0.89, mechanism:'High visit-to-visit systolic BP variability strongly predicts cerebrovascular events.'}]->(c);

MATCH (b:Biomarker {id:'B11'}), (c:Condition {id:'C12'})
MERGE (b)-[:INDICATES {source:'Framingham Heart Study', citation:'Kannel WB et al., Ann Intern Med 1979;90:85-91', evidence_level:'Observational Cohort', confidence:0.91, mechanism:'Elevated total cholesterol flags atherogenic lipoprotein excess.'}]->(c);

MATCH (b:Biomarker {id:'B18'}), (c:Condition {id:'C20'})
MERGE (b)-[:INDICATES {source:'KDIGO 2024', citation:'KDIGO CKD Work Group, Kidney Int 2024;105:S117-S314', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'UACR 30-300 mg/g defines moderately increased albuminuria.'}]->(c);

// Biomarker -> Pathway (ACTIVATES)
MATCH (b:Biomarker {id:'B01'}), (p:Pathway {id:'P12'})
MERGE (b)-[:ACTIVATES {source:'ACC/AHA 2017', citation:'Mitchell GF et al., Circulation 2010;121:505-511', evidence_level:'Mechanistic', confidence:0.94, mechanism:'Chronic pulsatile pressure accelerates elastin fragmentation and arterial stiffness.'}]->(p);

MATCH (b:Biomarker {id:'B01'}), (p:Pathway {id:'P13'})
MERGE (b)-[:ACTIVATES {source:'ESC Vascular Biology', citation:'Gimbrone MA, Circ Res 2016;118:620-636', evidence_level:'Mechanistic', confidence:0.93, mechanism:'Abnormal hemodynamic shear stress impairs endothelial nitric oxide synthase.'}]->(p);

MATCH (b:Biomarker {id:'B05'}), (p:Pathway {id:'P09'})
MERGE (b)-[:ACTIVATES {source:'DCCT/EDIC', citation:'Brownlee M, Diabetes 2005;54:1615-1625', evidence_level:'Mechanistic', confidence:0.96, mechanism:'Hyperglycemia accelerates intracellular and extracellular AGE formation.'}]->(p);

MATCH (b:Biomarker {id:'B06'}), (p:Pathway {id:'P03'})
MERGE (b)-[:ACTIVATES {source:'ADA / Mechanistic', citation:'Giacco F & Brownlee M, Circ Res 2010;107:1058-1070', evidence_level:'Mechanistic', confidence:0.94, mechanism:'Chronic glycemic exposure induces mitochondrial superoxide overproduction.'}]->(p);

MATCH (b:Biomarker {id:'B12'}), (p:Pathway {id:'P04'})
MERGE (b)-[:ACTIVATES {source:'ESC/EAS 2019', citation:'Libby P, Nature 2021;592:524-533', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Subendothelial oxidized LDL uptake transforms macrophages into foam cells.'}]->(p);

MATCH (b:Biomarker {id:'B09'}), (p:Pathway {id:'P19'})
MERGE (b)-[:ACTIVATES {source:'AHA Obesity Statement', citation:'Powell-Wiley TM et al., Circulation 2021;143:e984-e1010', evidence_level:'Mechanistic', confidence:0.93, mechanism:'Adipocyte hypertrophy increases IL-6/TNF-alpha and suppresses adiponectin.'}]->(p);

MATCH (b:Biomarker {id:'B15'}), (p:Pathway {id:'P15'})
MERGE (b)-[:ACTIVATES {source:'Metabolic Consensus', citation:'Samuel VT & Shulman GI, Cell 2012;148:852-871', evidence_level:'Mechanistic', confidence:0.91, mechanism:'Lipid intermediates (diacylglycerol/ceramides) blunt insulin receptor signaling.'}]->(p);

MATCH (b:Biomarker {id:'B04'}), (p:Pathway {id:'P11'})
MERGE (b)-[:ACTIVATES {source:'Autonomic Consensus', citation:'Grassi G et al., Circ Res 2015;116:976-990', evidence_level:'Observational Cohort', confidence:0.89, mechanism:'Elevated resting heart rate reflects heightened sympathetic efferent traffic.'}]->(p);

MATCH (b:Biomarker {id:'B16'}), (p:Pathway {id:'P01'})
MERGE (b)-[:ACTIVATES {source:'KDIGO 2024', citation:'Brewster UC & Perazella MA, Am J Med 2004;116:263-272', evidence_level:'Mechanistic', confidence:0.90, mechanism:'Nephron loss activates intrarenal renin-angiotensin-aldosterone signaling.'}]->(p);

// Pathway -> Condition (CONTRIBUTES_TO)
MATCH (p:Pathway {id:'P04'}), (c:Condition {id:'C23'})
MERGE (p)-[:CONTRIBUTES_TO {source:'AHA Vascular Biology', citation:'Libby P, Nature 2021;592:524-533', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Accumulating foam cells and necrotic cores build atherosclerotic plaque.'}]->(c);

MATCH (p:Pathway {id:'P05'}), (c:Condition {id:'C18'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ESC ACS Guidelines', citation:'Libby P, N Engl J Med 2013;368:2004-2013', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Fibrous cap rupture exposes thrombogenic core triggering coronary occlusion.'}]->(c);

MATCH (p:Pathway {id:'P02'}), (c:Condition {id:'C01'})
MERGE (p)-[:CONTRIBUTES_TO {source:'CANTOS / ESC', citation:'Ridker PM et al., N Engl J Med 2017;377:1119-1131', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Chronic arterial inflammation destabilizes coronary plaques.'}]->(c);

MATCH (p:Pathway {id:'P06'}), (c:Condition {id:'C03'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ADA 2025', citation:'DeFronzo RA, Diabetes 2009;58:773-795', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Progressive beta-cell secretory failure precipitates overt Type 2 diabetes.'}]->(c);

MATCH (p:Pathway {id:'P07'}), (c:Condition {id:'C24'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ADA 2025', citation:'DeFronzo RA, Diabetes 2009;58:773-795', evidence_level:'Mechanistic', confidence:0.96, mechanism:'Unsuppressed hepatic glucose output elevates fasting glycemia.'}]->(c);

MATCH (p:Pathway {id:'P08'}), (c:Condition {id:'C21'})
MERGE (p)-[:CONTRIBUTES_TO {source:'NIDDK', citation:'Petersen MC & Shulman GI, Physiol Rev 2018;98:2133-2223', evidence_level:'Mechanistic', confidence:0.95, mechanism:'Impaired skeletal muscle glucose disposal is the earliest hallmark of insulin resistance.'}]->(c);

MATCH (p:Pathway {id:'P09'}), (c:Condition {id:'C07'})
MERGE (p)-[:CONTRIBUTES_TO {source:'DCCT/EDIC', citation:'Tuttle KR et al., Diabetes Care 2014;37:2864-2883', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'AGE accumulation thickens glomerular basement membrane causing diabetic nephropathy.'}]->(c);

MATCH (p:Pathway {id:'P10'}), (c:Condition {id:'C06'})
MERGE (p)-[:CONTRIBUTES_TO {source:'KDIGO 2024', citation:'Alicic RZ et al., CJASN 2017;12:2032-2045', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Sustained intraglomerular hypertension causes progressive glomerulosclerosis.'}]->(c);

MATCH (p:Pathway {id:'P01'}), (c:Condition {id:'C02'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ACC/AHA 2017', citation:'Hall JE et al., Circ Res 2015;116:991-1006', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'RAAS-mediated vasoconstriction and volume retention sustain hypertension.'}]->(c);

MATCH (p:Pathway {id:'P12'}), (c:Condition {id:'C16'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ACC/AHA 2017', citation:'Lorell BH & Carabello BA, Circulation 2000;102:470-479', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Increased aortic impedance imposes chronic left ventricular afterload.'}]->(c);

MATCH (p:Pathway {id:'P17'}), (c:Condition {id:'C34'})
MERGE (p)-[:CONTRIBUTES_TO {source:'AHA/ACC/HFSA 2022', citation:'Paulus WJ & Tschope C, JACC 2013;62:263-271', evidence_level:'Class IIa / Level B', confidence:0.92, mechanism:'Coronary microvascular inflammation and fibrosis drive stiffened HFpEF.'}]->(c);

MATCH (p:Pathway {id:'P25'}), (c:Condition {id:'C05'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ESC AF 2024', citation:'Van Gelder IC et al., Eur Heart J 2024;45:3314-3414', evidence_level:'Class I / Level A', confidence:0.93, mechanism:'Atrial stretch and fibrosis create re-entrant circuits sustaining AF.'}]->(c);

MATCH (p:Pathway {id:'P19'}), (c:Condition {id:'C11'})
MERGE (p)-[:CONTRIBUTES_TO {source:'AHA 2021', citation:'Eckel RH et al., Lancet 2005;365:1415-1428', evidence_level:'Mechanistic', confidence:0.92, mechanism:'Adipokine dysregulation links obesity to dysglycemia, hypertension, and dyslipidemia.'}]->(c);

MATCH (p:Pathway {id:'P20'}), (c:Condition {id:'C19'})
MERGE (p)-[:CONTRIBUTES_TO {source:'AASLD 2023', citation:'Rinella ME et al., Hepatology 2023;77:1797-1835', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Increased de novo lipogenesis drives intrahepatic triglyceride accumulation.'}]->(c);

MATCH (p:Pathway {id:'P16'}), (c:Condition {id:'C08'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ADA 2025', citation:'Cheung N et al., Lancet 2010;376:124-136', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Retinal capillary pericyte loss and dropout cause ischemic retinopathy.'}]->(c);

MATCH (p:Pathway {id:'P18'}), (c:Condition {id:'C32'})
MERGE (p)-[:CONTRIBUTES_TO {source:'ADA / ESC', citation:'Vinik AI et al., Diabetes Care 2003;26:1553-1579', evidence_level:'Class IIa / Level B', confidence:0.89, mechanism:'Afferent cardiac nerve degeneration blunts anginal pain perception.'}]->(c);

// RiskFactor -> Condition / Pathway
MATCH (r:RiskFactor {id:'R01'}), (c:Condition {id:'C01'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'Framingham Heart Study', citation:'D Agostino RB et al., Circulation 2008;117:743-753', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Vascular aging increases cumulative atherosclerotic plaque and arterial stiffness.'}]->(c);

MATCH (r:RiskFactor {id:'R01'}), (c:Condition {id:'C03'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.93, mechanism:'Aging diminishes beta-cell proliferation and peripheral lean muscle mass.'}]->(c);

MATCH (r:RiskFactor {id:'R02'}), (c:Condition {id:'C01'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'ACC/AHA 2019', citation:'Arnett DK et al., Circulation 2019;140:e596-e646', evidence_level:'Observational Cohort', confidence:0.91, mechanism:'Earlier onset of coronary atherosclerosis in biological males.'}]->(c);

MATCH (r:RiskFactor {id:'R03'}), (c:Condition {id:'C01'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'INTERHEART 2004', citation:'Yusuf S et al., Lancet 2004;364:937-952', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'Tobacco smoke accelerates coronary thrombosis, vasospasm, and LDL oxidation.'}]->(c);

MATCH (r:RiskFactor {id:'R03'}), (p:Pathway {id:'P13'})
MERGE (r)-[:DRIVES {source:'AHA Tobacco Statement', citation:'Ambrose JA & Barua RS, JACC 2004;43:1731-1737', evidence_level:'Mechanistic', confidence:0.96, mechanism:'Free radicals in smoke directly scavenge endothelial nitric oxide.'}]->(p);

MATCH (r:RiskFactor {id:'R05'}), (c:Condition {id:'C01'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'ACC/AHA 2019', citation:'Arnett DK et al., Circulation 2019;140:e596-e646', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Inherited polygenic and lipoprotein(a) susceptibility accelerates CAD.'}]->(c);

MATCH (r:RiskFactor {id:'R06'}), (c:Condition {id:'C03'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'ADA 2025', citation:'Meigs JB et al., Diabetes Care 2000;23:1770-1776', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'First-degree family history doubles lifetime risk of Type 2 diabetes.'}]->(c);

MATCH (r:RiskFactor {id:'R07'}), (c:Condition {id:'C03'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'NIDDK / Pima Cohort', citation:'Nicholson WK et al., Diabetes Care 2006;29:2349-2354', evidence_level:'Observational Cohort', confidence:0.86, mechanism:'Repeated gestational insulin resistance stresses beta-cell reserve.'}]->(c);

MATCH (r:RiskFactor {id:'R08'}), (p:Pathway {id:'P08'})
MERGE (r)-[:DRIVES {source:'AHA Lifes Essential 8', citation:'Booth FW et al., Compr Physiol 2012;2:1143-1211', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Physical inactivity reduces AMPK-mediated GLUT4 muscle glucose uptake.'}]->(p);

MATCH (r:RiskFactor {id:'R09'}), (p:Pathway {id:'P22'})
MERGE (r)-[:DRIVES {source:'ACC/AHA 2017', citation:'Sacks FM et al., N Engl J Med 2001;344:3-10', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Excess sodium intake drives volume retention and vascular resistance.'}]->(p);

MATCH (r:RiskFactor {id:'R13'}), (c:Condition {id:'C21'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'ADA / AHA', citation:'Kahn SE et al., Nature 2006;444:840-846', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Visceral fat delivers portal free fatty acids inducing hepatic insulin resistance.'}]->(c);

MATCH (r:RiskFactor {id:'R24'}), (c:Condition {id:'C02'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'MediGraph Longitudinal Model', citation:'Allen NB et al., JAMA 2014;311:490-497', evidence_level:'Observational Cohort', confidence:0.90, mechanism:'Upward multi-visit BP trajectories predict midlife coronary calcification.'}]->(c);

MATCH (r:RiskFactor {id:'R25'}), (c:Condition {id:'C03'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'MediGraph Longitudinal Model', citation:'Tabak AG et al., Lancet 2009;373:2215-2221', evidence_level:'Observational Cohort', confidence:0.91, mechanism:'Consecutive increases in fasting glucose/HbA1c signal failing compensation.'}]->(c);

MATCH (r:RiskFactor {id:'R26'}), (c:Condition {id:'C35'})
MERGE (r)-[:ELEVATES_RISK_OF {source:'MediGraph Early Pattern Engine', citation:'Kivimaki M et al., Lancet Public Health 2022;7:e242-e251', evidence_level:'Observational Cohort', confidence:0.89, mechanism:'Simultaneous worsening across >=3 biomarkers accelerates multimorbidity.'}]->(c);

// Condition -> Condition (COMPLICATES_TO) for 2-3 hop discovery
MATCH (c1:Condition {id:'C02'}), (c2:Condition {id:'C01'})
MERGE (c1)-[:COMPLICATES_TO {source:'ACC/AHA 2017', citation:'Lewington S et al., Lancet 2002;360:1903-1913', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Every 20 mmHg SBP increase doubles ischemic heart disease mortality.'}]->(c2);

MATCH (c1:Condition {id:'C02'}), (c2:Condition {id:'C10'})
MERGE (c1)-[:COMPLICATES_TO {source:'AHA/ASA 2024', citation:'Whelton PK et al., Hypertension 2018;71:e13-e115', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Hypertension is the single strongest modifiable driver of ischemic and hemorrhagic stroke.'}]->(c2);

MATCH (c1:Condition {id:'C02'}), (c2:Condition {id:'C04'})
MERGE (c1)-[:COMPLICATES_TO {source:'AHA/ACC/HFSA 2022', citation:'Levy D et al., JAMA 1996;275:1557-1562', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Chronic pressure overload induces LVH progressing to heart failure.'}]->(c2);

MATCH (c1:Condition {id:'C02'}), (c2:Condition {id:'C33'})
MERGE (c1)-[:COMPLICATES_TO {source:'KDIGO 2024', citation:'Bidani AK & Griffin KA, Hypertension 2004;44:595-601', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Hypertensive arteriolar nephrosclerosis reduces functioning nephrons.'}]->(c2);

MATCH (c1:Condition {id:'C03'}), (c2:Condition {id:'C01'})
MERGE (c1)-[:COMPLICATES_TO {source:'ADA 2025 / ESC', citation:'Emerging Risk Factors Collaboration, Lancet 2010;375:2215-2222', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Diabetes confers ~2x excess risk of coronary artery disease.'}]->(c2);

MATCH (c1:Condition {id:'C03'}), (c2:Condition {id:'C07'})
MERGE (c1)-[:COMPLICATES_TO {source:'KDIGO 2024', citation:'KDIGO Diabetes Work Group, Kidney Int 2022;102:S1-S127', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Chronic hyperglycemia damages glomerular filtration barrier.'}]->(c2);

MATCH (c1:Condition {id:'C03'}), (c2:Condition {id:'C08'})
MERGE (c1)-[:COMPLICATES_TO {source:'ADA 2025', citation:'DCCT/EDIC Research Group, NEJM 2015;372:1722-1733', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Microvascular retinal ischemia and neovascularization.'}]->(c2);

MATCH (c1:Condition {id:'C03'}), (c2:Condition {id:'C27'})
MERGE (c1)-[:COMPLICATES_TO {source:'ADA 2025', citation:'Pop-Busui R et al., Diabetes Care 2017;40:136-154', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Axonal metabolic and microvascular injury causes distal sensory loss.'}]->(c2);

MATCH (c1:Condition {id:'C01'}), (c2:Condition {id:'C18'})
MERGE (c1)-[:COMPLICATES_TO {source:'ESC 2024', citation:'Vrints C et al., Eur Heart J 2024;45:3415-3537', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Coronary plaque erosion or rupture causes acute myocardial infarction.'}]->(c2);

MATCH (c1:Condition {id:'C01'}), (c2:Condition {id:'C04'})
MERGE (c1)-[:COMPLICATES_TO {source:'AHA/ACC/HFSA 2022', citation:'Heidenreich PA et al., Circulation 2022;145:e895-e1032', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Ischemic myocardial injury and scarring impair ventricular systolic function.'}]->(c2);

MATCH (c1:Condition {id:'C14'}), (c2:Condition {id:'C03'})
MERGE (c1)-[:COMPLICATES_TO {source:'ADA 2025', citation:'Knowler WC et al., NEJM 2002;346:393-403', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Annual progression from prediabetes to T2DM averages 5-10% without intervention.'}]->(c2);

MATCH (c1:Condition {id:'C11'}), (c2:Condition {id:'C03'})
MERGE (c1)-[:COMPLICATES_TO {source:'AHA / ADA', citation:'Ford ES et al., Diabetes Care 2008;31:1898-1904', evidence_level:'Observational Cohort', confidence:0.93, mechanism:'Metabolic syndrome elevates incident T2DM risk roughly fivefold.'}]->(c2);

MATCH (c1:Condition {id:'C11'}), (c2:Condition {id:'C01'})
MERGE (c1)-[:COMPLICATES_TO {source:'AHA / NHLBI', citation:'Mottillo S et al., JACC 2010;56:1113-1132', evidence_level:'Observational Cohort', confidence:0.92, mechanism:'Clustering of dyslipidemia, BP, and dysglycemia doubles CVD events.'}]->(c2);

MATCH (c1:Condition {id:'C23'}), (c2:Condition {id:'C09'})
MERGE (c1)-[:COMPLICATES_TO {source:'ACC/AHA PAD 2024', citation:'Gornik HL et al., Circulation 2024;149:e1313-e1410', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Systemic atheroma narrows iliac and femoropopliteal arterial beds.'}]->(c2);

MATCH (c1:Condition {id:'C23'}), (c2:Condition {id:'C28'})
MERGE (c1)-[:COMPLICATES_TO {source:'AHA/ASA 2024', citation:'Bushnell C et al., Stroke 2024;55:e344-e424', evidence_level:'Class I / Level A', confidence:0.93, mechanism:'Bifurcation plaque ulceration creates cerebral emboli.'}]->(c2);

// Condition -> Symptom (MANIFESTS_AS)
MATCH (c:Condition {id:'C01'}), (s:Symptom {id:'S01'})
MERGE (c)-[:MANIFESTS_AS {source:'ESC 2024', citation:'Vrints C et al., Eur Heart J 2024;45:3415-3537', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Supply-demand mismatch during effort evokes substernal angina.'}]->(s);

MATCH (c:Condition {id:'C01'}), (s:Symptom {id:'S03'})
MERGE (c)-[:MANIFESTS_AS {source:'ACC/AHA Chest Pain', citation:'Gulati M et al., Circulation 2021;144:e368-e454', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Exercise raises myocardial oxygen demand past stenotic coronary reserve.'}]->(s);

MATCH (c:Condition {id:'C04'}), (s:Symptom {id:'S04'})
MERGE (c)-[:MANIFESTS_AS {source:'AHA/ACC/HFSA 2022', citation:'Heidenreich PA et al., Circulation 2022;145:e895-e1032', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Elevated pulmonary capillary wedge pressure limits exertional ventilation.'}]->(s);

MATCH (c:Condition {id:'C04'}), (s:Symptom {id:'S06'})
MERGE (c)-[:MANIFESTS_AS {source:'AHA/ACC/HFSA 2022', citation:'Heidenreich PA et al., Circulation 2022;145:e895-e1032', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Systemic venous congestion and renal sodium retention cause peripheral edema.'}]->(s);

MATCH (c:Condition {id:'C03'}), (s:Symptom {id:'S08'})
MERGE (c)-[:MANIFESTS_AS {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Glucose exceeding renal threshold (~180 mg/dL) drives osmotic diuresis.'}]->(s);

MATCH (c:Condition {id:'C03'}), (s:Symptom {id:'S09'})
MERGE (c)-[:MANIFESTS_AS {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Hyperosmolar dehydration stimulates hypothalamic thirst centers.'}]->(s);

MATCH (c:Condition {id:'C27'}), (s:Symptom {id:'S12'})
MERGE (c)-[:MANIFESTS_AS {source:'ADA 2025', citation:'Pop-Busui R et al., Diabetes Care 2017;40:136-154', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Length-dependent sensory fiber degeneration causes distal paresthesia.'}]->(s);

MATCH (c:Condition {id:'C09'}), (s:Symptom {id:'S13'})
MERGE (c)-[:MANIFESTS_AS {source:'ACC/AHA PAD 2024', citation:'Gornik HL et al., Circulation 2024;149:e1313-e1410', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'Exertional skeletal muscle ischemia causes reproducible calf claudication.'}]->(s);

// Condition -> Guideline (SUPPORTED_BY)
MATCH (c:Condition {id:'C02'}), (g:Guideline {id:'G01'})
MERGE (c)-[:SUPPORTED_BY {source:'ACC/AHA 2017', citation:'Whelton PK et al., Hypertension 2018;71:e13-e115', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'Defines BP thresholds, out-of-office confirmation, and risk-based management.'}]->(g);

MATCH (c:Condition {id:'C01'}), (g:Guideline {id:'G02'})
MERGE (c)-[:SUPPORTED_BY {source:'ACC/AHA 2019', citation:'Arnett DK et al., Circulation 2019;140:e596-e646', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'Primary prevention risk estimation and lifestyle/pharmacologic risk reduction.'}]->(g);

MATCH (c:Condition {id:'C03'}), (g:Guideline {id:'G03'})
MERGE (c)-[:SUPPORTED_BY {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'Comprehensive diagnostic criteria, glycemic targets, and cardiorenal protection.'}]->(g);

MATCH (c:Condition {id:'C12'}), (g:Guideline {id:'G04'})
MERGE (c)-[:SUPPORTED_BY {source:'ESC/EAS 2019', citation:'Mach F et al., Eur Heart J 2020;41:111-188', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Risk-stratified LDL-C targets and ApoB evaluation.'}]->(g);

MATCH (c:Condition {id:'C06'}), (g:Guideline {id:'G05'})
MERGE (c)-[:SUPPORTED_BY {source:'KDIGO 2024', citation:'KDIGO CKD Work Group, Kidney Int 2024;105:S117-S314', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'CGA staging via eGFR and UACR for progression risk stratification.'}]->(g);

MATCH (c:Condition {id:'C04'}), (g:Guideline {id:'G14'})
MERGE (c)-[:SUPPORTED_BY {source:'AHA/ACC/HFSA 2022', citation:'Heidenreich PA et al., Circulation 2022;145:e895-e1032', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Stage A-D heart failure classification and biomarker screening.'}]->(g);

MATCH (c:Condition {id:'C14'}), (g:Guideline {id:'G09'})
MERGE (c)-[:SUPPORTED_BY {source:'USPSTF 2021', citation:'Davidson KW et al., JAMA 2021;326:736-743', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Recommends prediabetes/T2DM screening for adults aged 35-70 with BMI >=25.'}]->(g);

// Condition / Biomarker -> MonitoringConcept (MONITORED_BY)
MATCH (b:Biomarker {id:'B01'}), (m:MonitoringConcept {id:'M01'})
MERGE (b)-[:MONITORED_BY {source:'ACC/AHA 2017', citation:'Whelton PK et al., Hypertension 2018;71:e13-e115', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Out-of-office BP confirmation prevents white-coat misclassification.'}]->(m);

MATCH (b:Biomarker {id:'B06'}), (m:MonitoringConcept {id:'M02'})
MERGE (b)-[:MONITORED_BY {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Quarterly HbA1c assesses trajectory when glycemic goals are not yet met.'}]->(m);

MATCH (b:Biomarker {id:'B12'}), (m:MonitoringConcept {id:'M03'})
MERGE (b)-[:MONITORED_BY {source:'ESC/EAS 2019', citation:'Mach F et al., Eur Heart J 2020;41:111-188', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Periodic lipid testing tracks atherogenic lipoprotein burden.'}]->(m);

MATCH (c:Condition {id:'C03'}), (m:MonitoringConcept {id:'M04'})
MERGE (c)-[:MONITORED_BY {source:'ADA 2025 / KDIGO 2024', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Annual UACR screening detects incipient diabetic kidney disease.'}]->(m);

MATCH (c:Condition {id:'C03'}), (m:MonitoringConcept {id:'M14'})
MERGE (c)-[:MONITORED_BY {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.97, mechanism:'Dilated retinal exams identify sight-threatening retinopathy early.'}]->(m);

MATCH (c:Condition {id:'C03'}), (m:MonitoringConcept {id:'M15'})
MERGE (c)-[:MONITORED_BY {source:'ADA 2025', citation:'ADA Standards of Care, Diabetes Care 2025;48(Suppl 1)', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Annual monofilament testing prevents neuropathic foot ulceration.'}]->(m);

MATCH (c:Condition {id:'C01'}), (m:MonitoringConcept {id:'M06'})
MERGE (c)-[:MONITORED_BY {source:'ESC 2024', citation:'Vrints C et al., Eur Heart J 2024;45:3415-3537', evidence_level:'Class I / Level A', confidence:0.94, mechanism:'Resting ECG evaluates baseline conduction and ischemic changes.'}]->(m);

MATCH (b:Biomarker {id:'B24'}), (m:MonitoringConcept {id:'M07'})
MERGE (b)-[:MONITORED_BY {source:'ACC/AHA Chest Pain', citation:'Gulati M et al., Circulation 2021;144:e368-e454', evidence_level:'Class IIa / Level B', confidence:0.91, mechanism:'ST depression warrants structured functional or anatomic ischemic evaluation.'}]->(m);

MATCH (c:Condition {id:'C35'}), (m:MonitoringConcept {id:'M23'})
MERGE (c)-[:MONITORED_BY {source:'MediGraph Safety Framework', citation:'MediGraph Clinical Decision Support Architecture', evidence_level:'Mechanistic', confidence:0.92, mechanism:'Multi-indicator deterioration flags prompt timely clinician longitudinal review.'}]->(m);

MATCH (c:Condition {id:'C02'}), (m:MonitoringConcept {id:'M08'})
MERGE (c)-[:MONITORED_BY {source:'ACC/AHA 2017', citation:'Sacks FM et al., N Engl J Med 2001;344:3-10', evidence_level:'Class I / Level A', confidence:0.95, mechanism:'DASH-aligned sodium reduction supports blood pressure control.'}]->(m);

MATCH (c:Condition {id:'C11'}), (m:MonitoringConcept {id:'M09'})
MERGE (c)-[:MONITORED_BY {source:'AHA Lifes Essential 8', citation:'Lloyd-Jones DM et al., Circulation 2022;146:e18-e43', evidence_level:'Class I / Level A', confidence:0.96, mechanism:'Regular aerobic and resistance activity improves insulin sensitivity and BP.'}]->(m);

MATCH (r:RiskFactor {id:'R03'}), (m:MonitoringConcept {id:'M10'})
MERGE (r)-[:MONITORED_BY {source:'ACC/AHA 2019', citation:'Arnett DK et al., Circulation 2019;140:e596-e646', evidence_level:'Class I / Level A', confidence:0.98, mechanism:'Structured cessation counseling substantially reduces cardiovascular events.'}]->(m);

MATCH (c:Condition {id:'C01'}), (m:MonitoringConcept {id:'M25'})
MERGE (c)-[:MONITORED_BY {source:'ACC/AHA 2019', citation:'Arnett DK et al., Circulation 2019;140:e596-e646', evidence_level:'Class I / Level A', confidence:0.99, mechanism:'Clinician-patient shared decision-making aligns risk communication with patient goals.'}]->(m);
