# Space-Dodger 🚀

A Python arcade game where the difficulty adapts to how well you play.

## Features

- Shaded, tumbling asteroids
- Ship with momentum, banking and an engine flame
- Shooting: bigger rocks take more hits and score more
- Explosions and screen shake
- All graphics drawn by the code

## Run it

Needs Python 3 on a computer with a screen (for example, from VS Code). It does not run in Google Colab.

```bash
pip install -r requirements.txt
python dodger.py
```

## Controls

- Left / Right arrows: move
- Space: start, shoot (hold to keep firing) or play again
- P: pause

## Adaptive difficulty

Every 5 seconds without a crash, rocks fall faster and more often. A crash makes the game easier again. These are simple rules, not a trained model.

<!-- & "C:\Users\BVK15\anaconda3\python.exe" Dodger.py -->  
K@vy@
