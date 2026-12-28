//#use sampling
uniform int u_n; uniform float u_sx[60], u_sy[60];
in vec3 v_inv0, v_inv1; in float v_id, v_al;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 s = vec2(dot(v_inv0, vec3(xy, 1.0)), dot(v_inv1, vec3(xy, 1.0)));
  vec2 rs = floor(s + 0.5);
  int id = int(v_id + 0.5);
  float best = 1e18;
  int win = -1;
  for (int i = 0; i < u_n; i++) {
    vec2 d = rs - vec2(u_sx[i], u_sy[i]);
    float dist = dot(d, d);
    if (dist < best) { best = dist; win = i; }
  }
  if (win != id) discard;
  vec4 c = bil_clear(s);
  float a = c.a * v_al;
  o = vec4(c.rgb * a, a);
}
