import numpy as np
import pandas as pd

from modules.distance import DistanceCalculator


class FacilityOptimizer:
    """Greedy weighted p-median-style optimizer with transparent distance metrics.

    The optional max_distance_km caps the optimization penalty only. Actual
    straight-line distances are retained separately for honest reporting.
    """

    def __init__(
        self,
        demand_points,
        candidate_sites,
        num_facilities=5,
        existing_facilities=None,
        max_distance_km=None
    ):
        self.demand = demand_points.copy()
        self.candidates = candidate_sites.copy()
        self.existing = (
            existing_facilities.copy()
            if existing_facilities is not None
            else pd.DataFrame(columns=["latitude", "longitude"])
        )
        self.num_facilities = num_facilities
        self.max_distance_km = max_distance_km
        self.selected_sites = None
        self.objective_value = None
        self.baseline_objective_value = None
        self.baseline_distances = None

    def validate_data(self):
        required = ["latitude", "longitude"]

        for name, df in [
            ("Demand points", self.demand),
            ("Candidate sites", self.candidates),
        ]:
            if df.empty:
                raise ValueError(f"{name} dataset is empty.")
            if not all(col in df.columns for col in required):
                raise ValueError(
                    f"{name} must contain latitude and longitude."
                )
            if df[required].isna().any().any():
                raise ValueError(
                    f"{name} contains missing coordinates."
                )

        if not self.existing.empty:
            if not all(col in self.existing.columns for col in required):
                raise ValueError(
                    "Existing facilities must contain latitude and longitude."
                )
            if self.existing[required].isna().any().any():
                raise ValueError(
                    "Existing facilities contain missing coordinates."
                )

        if not isinstance(self.num_facilities, int) or self.num_facilities < 1:
            raise ValueError("Number of facilities must be a positive integer.")
        if self.num_facilities > len(self.candidates):
            raise ValueError(
                "Requested facilities exceed available candidate sites."
            )
        if self.max_distance_km is not None and self.max_distance_km <= 0:
            raise ValueError("Maximum distance must be greater than zero.")

    def get_weights(self):
        if "weight" in self.demand.columns:
            weights = pd.to_numeric(
                self.demand["weight"], errors="coerce"
            ).fillna(1).to_numpy(dtype=float)
        else:
            weights = np.ones(len(self.demand), dtype=float)

        if np.any(~np.isfinite(weights)) or np.any(weights < 0) or weights.sum() <= 0:
            raise ValueError(
                "Demand weights must be finite, non-negative, "
                "and have a positive total."
            )
        return weights

    def calculate_distances(self, points, sites):
        return DistanceCalculator.haversine(
            points["latitude"].to_numpy()[:, np.newaxis],
            points["longitude"].to_numpy()[:, np.newaxis],
            sites["latitude"].to_numpy()[np.newaxis, :],
            sites["longitude"].to_numpy()[np.newaxis, :]
        )

    def _penalized_distances(self, distances):
        """Return capped distances for the optimization objective only."""
        if self.max_distance_km is None:
            return distances
        return np.minimum(distances, self.max_distance_km)

    def optimize(self):
        self.validate_data()
        weights = self.get_weights()

        candidate_distances = self.calculate_distances(
            self.demand, self.candidates
        )

        if not self.existing.empty:
            existing_distances = self.calculate_distances(
                self.demand, self.existing
            )
            baseline_distances = np.min(existing_distances, axis=1)
        else:
            baseline_distances = np.full(len(self.demand), np.inf)

        self.baseline_distances = baseline_distances.copy()
        baseline_penalty = self._penalized_distances(baseline_distances)
        self.baseline_objective_value = float(
            np.sum(weights * baseline_penalty)
        )

        nearest_distances = baseline_distances.copy()
        selected_indices = []
        available = set(range(len(self.candidates)))

        # Greedy selection minimizes the weighted, optionally capped
        # distance objective. This is a heuristic, not a global optimum.
        for _ in range(self.num_facilities):
            best_index = None
            best_cost = np.inf

            for index in available:
                proposed_distances = np.minimum(
                    nearest_distances, candidate_distances[:, index]
                )
                cost = float(np.sum(
                    weights * self._penalized_distances(proposed_distances)
                ))

                if cost < best_cost:
                    best_cost = cost
                    best_index = index

            if best_index is None:
                break

            selected_indices.append(best_index)
            nearest_distances = np.minimum(
                nearest_distances, candidate_distances[:, best_index]
            )
            available.remove(best_index)

        self.selected_sites = self.candidates.iloc[selected_indices].copy()
        self.selected_sites.reset_index(drop=True, inplace=True)

        # Preserve uncapped distances for truthful coverage reporting.
        final_distances = nearest_distances
        final_penalties = self._penalized_distances(final_distances)

        self.demand["baseline_nearest_distance_km"] = baseline_distances
        self.demand["nearest_facility_distance_km"] = final_distances
        self.demand["optimization_penalty_distance_km"] = final_penalties
        self.demand["distance_improvement_km"] = (
            baseline_distances - final_distances
        )
        self.objective_value = float(np.sum(weights * final_penalties))

        print("\nGeoOpt optimization completed!")
        print(f"Facilities selected: {len(selected_indices)}")
        print(f"Baseline weighted objective: {self.baseline_objective_value:.2f}")
        print(f"Optimized weighted objective: {self.objective_value:.2f}")
        print(f"Average actual distance: {np.mean(final_distances):.2f} km")

        return self.selected_sites

    def get_results(self):
        if self.selected_sites is None:
            raise ValueError("Run optimize() first.")

        return {
            "selected_sites": self.selected_sites,
            "objective_value": self.objective_value,
            "baseline_objective_value": self.baseline_objective_value,
            "demand_analysis": self.demand,
        }
