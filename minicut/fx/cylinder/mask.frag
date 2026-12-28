uniform float u_R, u_mh;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 nxy = (xy - u_size * 0.5) / u_mh;
  float ins = (abs(nxy.x / u_R) < 1.0 && abs(nxy.y) < u_R * 1.3) ? 1.0 : 0.0;
  o = vec4(ins, 0.0, 0.0, 1.0);
}
