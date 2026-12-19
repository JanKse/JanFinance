from sqlalchemy.orm import Session

from app.database import Base


class Repository[M: Base]:
    model: type[M]

    def __init__(self, session: Session):
        self.session = session

    def get(self, id: int) -> M | None:
        return self.session.get(self.model, id)

    def add(self, row: M) -> M:
        """Flushes, so that the generated id is available."""
        self.session.add(row)
        self.session.flush()
        return row

    def delete(self, row: M) -> None:
        self.session.delete(row)
