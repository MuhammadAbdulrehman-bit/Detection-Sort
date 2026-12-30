const GRID_WIDTH = 128;

function overlap(a, b) {
  const width = Math.max(0, Math.min(a[0]+a[2], b[0]+b[2])-Math.max(a[0], b[0]));
  const height = Math.max(0, Math.min(a[1]+a[3], b[1]+b[3])-Math.max(a[1], b[1]));
  const area = width*height;
  return area/(a[2]*a[3]+b[2]*b[3]-area);
}

// How close an old track is to a new box (0 = far, 1 = same place).
// Uses overlap AND distance, so a fast walker is still matched.
function closeness(track, box, now) {
  const p = projectBox(track, now);
  const iou = overlap(p, box);
  const dx = (p[0]+p[2]/2) - (box[0]+box[2]/2);
  const dy = (p[1]+p[3]/2) - (box[1]+box[3]/2);
  const dist = Math.hypot(dx, dy) / Math.max(p[2], p[3], box[2], box[3]);
  return Math.max(iou, 0.5*Math.max(0, 1 - dist/0.8));
}

class PersonMotion {
  reset() {
    this.last = null;
    this.tracks = [];
  }

  constructor() {
    this.nextId = 1;
    this.reset();
  }

  select(gray, width, height, detections, scaleX, scaleY, now) {
    const people = detections.filter(item => item.class === 'person');
    const before = this.last;
    this.last = gray;
    if (!before || before.length !== gray.length) {
      this.tracks = [];
      return [];
    }
    // Compensate for uniform exposure changes before counting moving pixels.
    let shift = 0;
    for (let i=0; i<gray.length; i++) shift += gray[i]-before[i];
    shift /= gray.length;
    const changes = gray.map((v,i)=> Math.abs(v-before[i]-shift)>18 ? 1 : 0);
    const globalFraction = changes.reduce((sum,v)=>sum+v,0)/changes.length;
    // A big change usually means a person is close to the camera.
    // We no longer delete the tracks here.
    const sceneJump = globalFraction > 0.45;
    const available = this.tracks;
    this.tracks = [];
    const active = [];
    for (const item of people) {
      const [x,y,w,h] = item.bbox;
      const left = Math.max(0,Math.ceil((x+0.2*w)*scaleX));
      const right = Math.min(width,Math.floor((x+0.8*w)*scaleX));
      const top = Math.max(0,Math.ceil((y+0.08*h)*scaleY));
      const bottom = Math.min(height,Math.floor((y+0.75*h)*scaleY));
      let count = 0;
      for (let row=top; row<bottom; row++)
        for (let col=left; col<right; col++) count += changes[row*width+col];
      const size = Math.max(0,right-left)*Math.max(0,bottom-top);
      const coverage = (w*scaleX)*(h*scaleY)/(width*height);
      const moving =
        (size>=16 && count/size > Math.max(0.045,globalFraction*1.5)) ||
        (sceneJump && coverage > 0.25);   // big person close to camera = moving
      const matches = available.map(track => ({
        track, score: closeness(track,item.bbox,now)
      })).sort((a,b) => b.score-a.score);
      const best = matches[0];
      const crowded = people.some(other => other !== item && overlap(item.bbox,other.bbox)>0.32);
      const ambiguous = matches.length > 1 && best.score > 0.2 &&
        best.score-matches[1].score < 0.12;
      let track;
      if (best && best.score > 0.2 && now-best.track.time < 2000) {
        track = best.track;
        available.splice(available.indexOf(track),1);
        const dt = Math.max(1,now-track.time);
        track.vx = (x-track.box[0])/dt;
        track.vy = (y-track.box[1])/dt;
        if (crowded || ambiguous || best.score < 0.45 || now >= track.until) {
          track.identity = null;
        }
      } else {
        track = {id:this.nextId++, until:0, vx:0, vy:0};
      }
      track.box = item.bbox;
      track.time = now;
      item.track = track;
      item.crowded = crowded || ambiguous;
      if (moving) track.until = now+4000;
      this.tracks.push(track);
      active.push(item);
    }
    // Keep tracks that were not seen this time (YOLO sometimes misses a frame).
    for (const track of available) if (now-track.time < 2000) this.tracks.push(track);
    return active;
  }
}

// Extrapolate only briefly between detections to limit drift at low frame rates.
function projectBox(track, now) {
  const dt = Math.min(200, Math.max(0,now-track.time));
  const [x,y,w,h] = track.box;
  return [x+track.vx*dt, y+track.vy*dt, w,h];
}