from dataclasses import dataclass

from predictor.ml import params


@dataclass(frozen=True)
class TrainConfig:
    num_boost_round: int = params.NUM_BOOST_ROUND
    min_boost_round: int = params.MIN_BOOST_ROUND
    early_stopping_rounds: int = params.EARLY_STOPPING_ROUNDS
    min_data_in_leaf: int = params.MIN_DATA_IN_LEAF
    num_threads: int = params.NUM_THREADS
    seed: int = params.SEED
