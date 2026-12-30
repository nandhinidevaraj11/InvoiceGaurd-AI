export interface Line {
  description: string | null; quantity: string | null; unit_price: string | null;
  tax_rate: string | null; tax_amount: string | null; line_total: string | null;
}
export interface Summary {
  id: string; original_filename: string; vendor_name: string | null;
  invoice_number: string | null; invoice_date: string | null; currency: string | null;
  grand_total: string | null; processing_status: string; verification_status: string;
  approval_status: string; payment_status: string; created_at: string;
}
export interface Result {
  rule_code: string; status: string; message: string; matched_invoice_id: string | null;
}
export interface Detail extends Summary {
  vendor_address: string | null; vendor_tax_id: string | null; due_date: string | null;
  po_number: string | null; subtotal: string | null; tax_total: string | null;
  discount: string | null; amount_paid: string | null; amount_due: string | null;
  line_items: Line[]; mime_type: string; version: number; uploaded_by: string;
  field_confidence: Record<string, string>; unreadable_fields: string[]; results: Result[];
}
export interface History {
  invoice_id: string; actor: string; action: string; reason: string | null; created_at: string;
}
export interface Stats {
  total: number; processed: number; pending_review: number; approved: number;
  rejected: number; potential_duplicates: number; recent_activity: History[];
}
