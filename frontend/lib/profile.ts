/** Profile field metadata for the "Did I understand correctly?" editor. */
export type FieldKind = "number" | "bool" | "enum" | "state";

export const ENUM_OPTIONS: Record<string, string[]> = {
  gender: ["male", "female", "transgender"],
  residence: ["rural", "urban"],
  category: ["general", "obc", "sc", "st", "ews"],
  marital_status: ["single", "married", "widowed", "divorced"],
  occupation: ["farmer", "student", "salaried", "self_employed", "daily_wage", "street_vendor", "artisan", "unemployed", "homemaker", "retired"],
  education_level: ["none", "primary", "secondary", "higher_secondary", "graduate", "postgraduate"],
};

export const NUMBER_FIELDS: Record<string, { min: number; max: number; step: number }> = {
  age: { min: 0, max: 120, step: 1 },
  annual_income: { min: 0, max: 100000000, step: 1000 },
  land_owned_acres: { min: 0, max: 10000, step: 0.1 },
  disability_percent: { min: 0, max: 100, step: 1 },
  num_children: { min: 0, max: 20, step: 1 },
};

export function fieldKind(field: string): FieldKind {
  if (field === "state") return "state";
  if (field in ENUM_OPTIONS) return "enum";
  if (field in NUMBER_FIELDS) return "number";
  return "bool";
}

/** State codes with English and Hindi names (matches the backend list). */
export const STATES: [string, string, string][] = [
  ["AP", "Andhra Pradesh", "आंध्र प्रदेश"], ["AR", "Arunachal Pradesh", "अरुणाचल प्रदेश"], ["AS", "Assam", "असम"],
  ["BR", "Bihar", "बिहार"], ["CG", "Chhattisgarh", "छत्तीसगढ़"], ["GA", "Goa", "गोवा"], ["GJ", "Gujarat", "गुजरात"],
  ["HR", "Haryana", "हरियाणा"], ["HP", "Himachal Pradesh", "हिमाचल प्रदेश"], ["JH", "Jharkhand", "झारखंड"],
  ["KA", "Karnataka", "कर्नाटक"], ["KL", "Kerala", "केरल"], ["MP", "Madhya Pradesh", "मध्य प्रदेश"],
  ["MH", "Maharashtra", "महाराष्ट्र"], ["MN", "Manipur", "मणिपुर"], ["ML", "Meghalaya", "मेघालय"], ["MZ", "Mizoram", "मिज़ोरम"],
  ["NL", "Nagaland", "नागालैंड"], ["OD", "Odisha", "ओडिशा"], ["PB", "Punjab", "पंजाब"], ["RJ", "Rajasthan", "राजस्थान"],
  ["SK", "Sikkim", "सिक्किम"], ["TN", "Tamil Nadu", "तमिलनाडु"], ["TG", "Telangana", "तेलंगाना"], ["TR", "Tripura", "त्रिपुरा"],
  ["UP", "Uttar Pradesh", "उत्तर प्रदेश"], ["UK", "Uttarakhand", "उत्तराखंड"], ["WB", "West Bengal", "पश्चिम बंगाल"],
  ["AN", "Andaman and Nicobar Islands", "अंडमान और निकोबार"], ["CH", "Chandigarh", "चंडीगढ़"],
  ["DH", "Dadra and Nagar Haveli and Daman and Diu", "दादरा और नगर हवेली और दमन और दीव"], ["DL", "Delhi", "दिल्ली"],
  ["JK", "Jammu and Kashmir", "जम्मू और कश्मीर"], ["LA", "Ladakh", "लद्दाख"], ["LD", "Lakshadweep", "लक्षद्वीप"], ["PY", "Puducherry", "पुडुचेरी"],
];
