import React from 'react';
import { Composition, registerRoot } from 'remotion';
import timeline from './timeline.json';
import { DemoVideo } from './DemoVideo.jsx';

export function RemotionRoot() {
  return (
    <Composition
      id="McpPreflightDemo"
      component={DemoVideo}
      durationInFrames={timeline.frames}
      fps={timeline.fps || 30}
      width={1920}
      height={1080}
    />
  );
}

registerRoot(RemotionRoot);
