CREATE TABLE IF NOT EXISTS submissions (
 id uuid PRIMARY KEY, meal_date date NOT NULL, device_id uuid NOT NULL,
 breakfast boolean NOT NULL, lunch boolean NOT NULL, evening_snacks boolean NOT NULL, dinner boolean NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 CHECK (breakfast OR lunch OR evening_snacks OR dinner)
);
CREATE INDEX IF NOT EXISTS submissions_meal_date ON submissions(meal_date);
