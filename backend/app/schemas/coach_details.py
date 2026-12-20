from pydantic import BaseModel, Field, field_validator


class CoachDetails(BaseModel):
    target_audience: str | None = Field(default=None, max_length=800)
    training_goals: str | None = Field(default=None, max_length=1000)
    training_locations: str | None = Field(default=None, max_length=800)
    first_session: str | None = Field(default=None, max_length=1500)

    @field_validator('target_audience', 'training_goals', 'training_locations', 'first_session')
    @classmethod
    def clean_details(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None
