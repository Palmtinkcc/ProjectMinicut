//#use sampling
uniform float u_ang, u_R; uniform vec2 u_c;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 d = xy - u_c;
  float r = length(d);
  float t = clamp(1.0 - r / u_R, 0.0, 1.0);
  float th = u_ang * t * t * (3.0 - 2.0 * t);
  float cs = cos(th), sn = sin(th);
  vec2 s = u_c + vec2(d.x * cs + d.y * sn, -d.x * sn + d.y * cs);
  o = bil(s);
}
