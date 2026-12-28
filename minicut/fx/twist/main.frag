//#use sampling
uniform float u_ang, u_sp, u_lift;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = u_in_sz * 0.5;
  float ang = u_ang * ((xy.y - c.y) / u_in_sz.y) + u_sp;
  float dx = xy.x - c.x;
  vec2 s = vec2(c.x + dx * cos(ang), xy.y + dx * sin(ang) * u_lift);
  o = bil(s);
}
