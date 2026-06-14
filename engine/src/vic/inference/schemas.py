"""JSON schema the LLM must conform to when segmenting a page into endpoint candidates.

Schemas are returned as field lists (not raw JSON Schema) so the model produces clean structured
output we can validate, rather than free-form nested schemas.
"""

SEGMENTATION_SCHEMA = {
    "type": "object",
    "properties": {
        "endpoints": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "method": {"type": "string"},
                    "path": {"type": "string"},
                    "summary": {"type": "string"},
                    "parameters": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "location": {"type": "string"},
                                "required": {"type": "boolean"},
                                "type": {"type": "string"},
                                "description": {"type": "string"},
                            },
                            "required": ["name", "location", "type"],
                        },
                    },
                    "request_fields": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "type": {"type": "string"},
                                "required": {"type": "boolean"},
                            },
                            "required": ["name", "type"],
                        },
                    },
                    "response_fields": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "type": {"type": "string"},
                                "nullable": {"type": "boolean"},
                            },
                            "required": ["name", "type"],
                        },
                    },
                    "evidence_type": {"type": "string"},
                    "source_quote": {"type": "string"},
                },
                "required": ["method", "path", "summary"],
            },
        }
    },
    "required": ["endpoints"],
}
