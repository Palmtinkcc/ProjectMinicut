//#use sampling
uniform mat3 u_Hi; uniform float u_sh;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec3 q = u_Hi * vec3(xy, 1.0);
  if (abs(q.z) < 1e-6) { o = vec4(0.0); return; }
  vec2 s = q.xy / q.z;
  vec4 c = bil_clear(s);
  o = vec4(clamp(c.rgb * u_sh, 0.0, 1.0), c.a);
}
