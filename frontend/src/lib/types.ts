export interface Trek {
  reason?: string;
  embedding_status?: string;
  id: string;
  name: string;
  description: string;
  difficulty: string;
  altitude: number | null;
  duration_days: number;
  season: string | null;
  region: string;
  tags: string | null;
}

export interface CatalogueTrek extends Trek {
  next_departure?: string | null;
  from_price?: number | null;
  available_seats?: number | null;
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
}

export interface Batch {
  id: string;
  trek_id: string;
  start_date: string;
  end_date: string;
  price: number;
  approved_free: boolean;
  seats_total: number;
  seats_available: number;
  guide_name: string | null;
}

export interface TrekDetail extends Trek {
  batches: Batch[];
}

export interface BookingOrder {
  booking_id: string;
  razorpay_order_id: string;
  razorpay_key_id: string;
  amount: number;
  amount_paise: number;
  currency: string;
}

export interface BookingDetail {
  id: string;
  batch_id: string;
  status: string;
  participant_count: number;
  total_amount: number;
  amount_paid: number;
  payment_status: string;
  refund_amount: number;
  created_at: string;
  trek_id: string;
  trek_name: string;
  start_date: string;
  end_date: string;
  guide_name: string | null;
  participants: (string | null)[];
  can_cancel: boolean;
  cancel_refund_amount: number | null;
  cancel_refund_percent: number | null;
}

export interface AdminBooking {
  id: string;
  user_name: string;
  user_email: string;
  trek_name: string;
  start_date: string;
  end_date: string;
  participant_count: number;
  status: string;
  payment_status: string;
  amount_paid: number;
  refund_amount: number;
  created_at: string;
}

export interface WishlistTrek {
  trek_id: string;
  name: string;
  difficulty: string;
  region: string;
  season: string | null;
}

export interface Review {
  id: string;
  user_id: string;
  trek_id: string;
  rating: number;
  text: string | null;
  created_at: string;
}

export interface ItineraryStop {
  id: string;
  planned_trek_id: string;
  order: number;
  location: string;
  notes: string | null;
  planned_date: string | null;
}

export interface PublicPlannedTrek {
  id: string;
  name: string;
  description: string;
  region: string;
  difficulty: string;
  expected_cost: number;
  visibility: string;
  likes_count: number;
}

export interface PlannedTrek extends PublicPlannedTrek {
  user_id: string;
  start_point: string;
  end_point: string;
  planned_start_date: string;
  planned_end_date: string;
  participant_count: number;
  notes: string | null;
  status: string;
  stops: ItineraryStop[];
  participant_names: (string | null)[];
}

export interface ChatMessage {
  question: string;
  answer: string;
}
