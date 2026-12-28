//#use sampling
uniform float u_k, u_R; uniform vec2 u_c;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 d = xy - u_c;
  float r = length(d);
  vec2 s = xy;
  if (r < u_R) {
    float t = clamp(r / u_R, 0.0, 1.0);
    s = u_c + d * (1.0 - u_k * (1.0 - t * t));
  }
  o = bil(s);
}
