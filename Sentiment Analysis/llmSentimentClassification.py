#llmSentimentClassification.py

from pydantic import BaseModel, Field


class LLMSentimentClassification(BaseModel):
    
    sentiment: str = Field(
        ...,
        description= "sentiment of text",
        enum = ["positive", "negative", "neutral"]
    )

    score: float = Field(
        ..., 
        description= "score of sentiment",
        ge=-1,
        le=1 
    )

    justification: str = Field(
        ...,
        description= "justification of sentiment"
    )
    
    main_entity: str = Field(
        ..., 
        description= "main entity discussed in text"
    )
