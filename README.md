# SanukHub & NeuroDrift

Python desktop project containing a 3-in-1 Thai mini-game hub (`SanukHub`) and a simple neural-network car simulation (`NeuroDrift`).

## Contents
- `sanuk_hub/`: Tkinter mini-games (Rock-Paper-Scissors, Number Guessing 1-20, Trivia Quiz) with score saving
- `neurodrift/`: 2D car simulation trained with a NumPy neural network and genetic algorithm (supports manual drive mode with WASD)
- `tests/`: Unit tests for core modules

## Run
```bash
python main.py
```

Run tests:
```bash
python -m unittest discover -s tests -v
```
