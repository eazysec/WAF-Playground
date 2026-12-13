class NotFoundError(Exception):
    def __init__(self, entity: str, id: str):
        super().__init__(f"{entity} not found: {id}")
        self.entity = entity
        self.id = id


class ConflictError(Exception):
    def __init__(self, entity: str, field: str, value: str):
        super().__init__(f"{entity} with {field}={value} already exists")


class ValidationError(Exception):
    pass
