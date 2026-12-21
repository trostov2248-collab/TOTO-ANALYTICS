-- Forecast governance: immutable model versions and auditable pre-match forecasts.
CREATE TABLE model_versions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_key TEXT NOT NULL,
    version TEXT NOT NULL,
    description TEXT NOT NULL,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_key, version)
);
CREATE TABLE forecasts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    match_id BIGINT NOT NULL REFERENCES matches(id),
    model_version_id BIGINT NOT NULL REFERENCES model_versions(id),
    generated_at TIMESTAMPTZ NOT NULL,
    input_data_cutoff TIMESTAMPTZ NOT NULL,
    expected_home_goals NUMERIC(7,4),
    expected_away_goals NUMERIC(7,4),
    probability_home NUMERIC(8,7) NOT NULL,
    probability_draw NUMERIC(8,7) NOT NULL,
    probability_away NUMERIC(8,7) NOT NULL,
    probability_btts NUMERIC(8,7),
    probability_over_2_5 NUMERIC(8,7),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT forecasts_probabilities_valid CHECK (
      probability_home BETWEEN 0 AND 1 AND probability_draw BETWEEN 0 AND 1
      AND probability_away BETWEEN 0 AND 1
      AND ABS(probability_home + probability_draw + probability_away - 1) < 0.001
    ),
    CONSTRAINT forecasts_cutoff_before_generation CHECK (input_data_cutoff <= generated_at)
);
CREATE INDEX idx_forecasts_match_generated ON forecasts(match_id, generated_at DESC);
CREATE INDEX idx_forecasts_model_generated ON forecasts(model_version_id, generated_at DESC);
CREATE TABLE forecast_evaluations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    forecast_id BIGINT NOT NULL UNIQUE REFERENCES forecasts(id),
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actual_result TEXT NOT NULL CHECK (actual_result IN ('HOME', 'DRAW', 'AWAY')),
    brier_score NUMERIC(10,8) NOT NULL CHECK (brier_score BETWEEN 0 AND 2),
    log_loss NUMERIC(10,8) NOT NULL CHECK (log_loss >= 0 AND log_loss < 100)
);
CREATE INDEX idx_forecast_evaluations_time ON forecast_evaluations(evaluated_at DESC);
