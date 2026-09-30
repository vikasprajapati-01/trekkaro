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