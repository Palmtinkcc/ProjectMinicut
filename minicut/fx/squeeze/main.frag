//#use sampling
uniform float u_k; uniform int u_y;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = u_in_sz * 0.5;
  vec2 s;
  if (u_y == 0) {
    float t = 1.0 - abs(xy.y - c.y) / c.y;
    float f = 1.0 + u_k * t * t;
    s = vec2(c.x + (xy.x - c.x) * f, xy.y);
  } else {
    float t = 1.0 - abs(xy.x - c.x) / c.x;
    float f = 1.0 + u_k * t * t;
    s = vec2(xy.x, c.y + (xy.y - c.y) * f);
  }
  o = bil_clear(s);
}
