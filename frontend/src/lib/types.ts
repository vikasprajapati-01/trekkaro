export interface Trek {
  id: string;
  name: string;
  description: string;
  difficulty: string;
  altitude: number;
  duration_days: number;
  season: string;
  region: string;
  tags: string | null;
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
  seats_total: number;
  seats_available: number;
  guide_name: string | null;
}