# Film tests

All three sequences run on three short film clips that ClappeReal was not tuned on. The clips are not in the repository (copyright); these are the results from 2026-12-15 on the machine in [performance](performance.md).

| Clip | Length | What's in it |
|---|---|---|
| Bane (*The Dark Knight Rises*, plane interior) | 5.1 s, 1080p | three standing people inside a plane, low camera, the nearest cut off at the waist |
| Dune (*Dune: Part Two*, crowd) | 3.2 s | a crowd in a sandstorm, a woman in a wicker hood, the camera pushes in to her face |
| Parasite (*Parasite*, garden) | 3.5 s | a man seen from behind at a window, two women in a garden beyond it |

## Results

| Clip | Sequence 1 · scene | Sequence 2 · character | Sequence 3 · body animation |
|---|---|---|---|
| Bane | ok, 3:30 · floor and back wall; back wall flagged | ok, 8:33 · proportions not measured; face ok | ok, 6:33 |
| Dune | ok, 3:10 · floor only | ok, 7:35 · proportions not measured; body in 34/78 frames; face never seen | ok, 5:41 · body in 34/78 frames |
| Parasite | ok, 3:20 · floor, table, three chairs; all four flagged | ok, 8:27 · proportions not measured; face never seen | ok, 5:10 |

Times include opening and closing the editor. Every run finished; none of the clips is a good input, and the warnings say why.

## What this shows

- **Every run finishes and says what it could not do.** No clip shows a whole body, so Sequence 2 keeps the mannequin's proportions every time and says which lengths were not seen or were implausible. Where the face is never seen (Dune, Parasite), the head is left still with a warning.
- **Sequence 1 needs an interior with walls and furniture in view.** Bane gives a floor and a back wall; Dune (a crowd in sand) gives only a floor; Parasite finds the garden table and chairs, but through a glass wall, so they don't line up and are flagged.
- **Sequence 3 copes best.** The body solve ran on all three; Dune's crowd and fast push-in leave gaps (body in 34 of 78 frames).
- **Bug found and fixed:** on Bane the back wall was fitted in front of the floor and cut it to a negative size, so the scene was rejected. A back wall in front of the floor no longer cuts it.

Best input, as before: one person, the whole body in frame, in a room with its walls and furniture visible.
