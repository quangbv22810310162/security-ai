from abc import ABC, abstractmethod


class BaseAnalyzer(ABC):

    @abstractmethod
    def analyze(self, state_data, current_time):
        pass