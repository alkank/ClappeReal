# First prototype · Motion transfer from video to MetaHuman

**Goal**: when a user uploads a 3–5 second video, they can watch the body motion of the person in it on a ready-made MetaHuman in Unreal Engine. They should not have to build poses by hand or map bones one by one.

## Suggested first test

For the first test, pick a clip shot with a static camera, with no cuts, showing one person head to toe. These conditions make errors in the motion transfer easy to tell apart. The full set of supported video types is not decided yet.

In the four-second sample shot, the person stands still briefly, raises their right arm, steps to the side and lowers the arm. These moves check direction, timing and foot contact in one clip.

| Check | Expected result |
| --- | --- |
| Automatic transfer | After the video is chosen, a playable animation appears on the MetaHuman. |
| Direction and order | The MetaHuman raises its right arm, steps the same way and lowers the arm. |
| Timing | The moments the arm rises, the foot lands and the arm lowers match the source video. |
| Motion quality | The planted foot doesn't visibly slide. Arms and legs show no sudden changes of direction. |

## Later stages

Building the character's face and clothes from the video, transferring facial expressions, modelling the environment, and matching camera and lighting come in later stages.

## Open technical decisions

- Which Unreal Engine version and motion capture tool will be used?
- Will the video be chosen inside Unreal Editor or in a separate app?
- In what form will the animation be saved to the project, and how will it be played?

The first two are answered: Unreal Engine 5.9 with Epic's Markerless Motion Capture plugin, and the video is chosen from Unreal Editor. Details are in the [Sequence 3 design](superpowers/specs/2026-12-14-sequence3-video-to-metahuman-design.md).

## Development status

Sequence 3 works (December 14, 2026). One command ingests a video, extracts the body motion, retargets it onto the standard MetaHuman body skeleton (`metahuman_base_skel`, bone names compatible with Manny) and builds a comparison scene: an untextured body plays the animation while the source video plays beside it. The first test used a 6-second scene from The Matrix Reloaded; results are in the [API notes](api-notes.md).

For now only the body is transferred; face, fingers and the environment come later.

[Back to the ClappeReal home page](../README.md)
