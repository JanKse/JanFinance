from sqlalchemy import select

from app.models import Car, CarCost, Transaction
from app.repositories.base import Repository


class CarRepository(Repository[Car]):
    model = Car

    def all(self) -> list[Car]:
        return list(self.session.scalars(select(Car).order_by(Car.id)))


class CarCostRepository(Repository[CarCost]):
    model = CarCost

    def for_car(self, car_id: int) -> list[tuple[Transaction, CarCost]]:
        """Newest first."""
        query = (
            select(Transaction, CarCost)
            .join(CarCost, CarCost.transaction_id == Transaction.id)
            .where(CarCost.car_id == car_id)
            .order_by(Transaction.date.desc(), Transaction.id.desc())
        )
        return [(transaction, cost) for transaction, cost in self.session.execute(query)]
