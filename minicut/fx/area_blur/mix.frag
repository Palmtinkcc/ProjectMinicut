uniform sampler2D u_bl, u_am; uniform int u_opq;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec4 bl = texture(u_bl, v_uv);
  float m = texture(u_am, v_uv).r;
  if (u_opq == 1) {
    o = vec4(mix(c.rgb, bl.rgb, m), c.a);
  } else {
    float a = mix(c.a, bl.a, m);
    vec3 pm = mix(c.rgb * c.a, bl.rgb * bl.a, m);
    o = a > 1e-5 ? vec4(min(pm / a, vec3(1.0)), a) : vec4(0.0);
  }
}
