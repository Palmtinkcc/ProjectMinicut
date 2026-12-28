//#use sampling
uniform int u_nf; uniform mat3 u_h0, u_h1, u_h2; uniform vec3 u_k;
vec4 _sample_face(vec2 xy, mat3 Hi, float k) {
  vec3 q = Hi * vec3(xy, 1.0);
  if (abs(q.z) < 1e-6) return vec4(0.0);
  vec4 c = bil_clear(q.xy / q.z);
  return vec4(clamp(c.rgb * k, 0.0, 1.0), c.a);
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec4 acc = vec4(0.0);
  for (int i = 0; i < u_nf && i < 3; i++) {
    vec4 f = i == 0 ? _sample_face(xy, u_h0, u_k.x)
           : (i == 1 ? _sample_face(xy, u_h1, u_k.y) : _sample_face(xy, u_h2, u_k.z));
    if (f.a >= 0.98) { acc = f; }
    else if (f.a > 0.0) {
      acc = vec4(f.rgb * f.a + acc.rgb * (1.0 - f.a), max(acc.a, f.a));
    }
  }
  o = acc;
}
