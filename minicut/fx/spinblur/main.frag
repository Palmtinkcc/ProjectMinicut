//#use sampling
uniform float u_m[240]; uniform int u_n;
vec4 pm(ivec2 i) { vec4 c = fetch_rep(i); return vec4(c.rgb * c.a, c.a); }
void main() {
  vec3 p = vec3(floor(gl_FragCoord.xy), 1.0);
  vec4 acc = vec4(0.0);
  for (int k = 0; k < u_n; k++) {
    vec2 s = vec2(dot(vec3(u_m[6*k], u_m[6*k+1], u_m[6*k+2]), p), dot(vec3(u_m[6*k+3], u_m[6*k+4], u_m[6*k+5]), p));
    vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);
    acc += mix(mix(pm(i), pm(i + ivec2(1, 0)), t.x), mix(pm(i + ivec2(0, 1)), pm(i + ivec2(1, 1)), t.x), t.y);
  }
  acc /= float(u_n);
  o = vec4(acc.a > 0.0 ? clamp(acc.rgb / acc.a, 0.0, 1.0) : vec3(0.0), acc.a);
}
