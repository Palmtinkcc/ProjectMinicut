uniform sampler2D u_bl; uniform float u_bloom, u_vig, u_flick;
void main() {
  vec4 c0 = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 n = (xy / u_size - 0.5) * 2.0;
  float r2 = dot(n, n);
  vec3 fl = c0.rgb + texture(u_bl, v_uv).rgb * u_bloom;
  float v = 1.0 - clamp(r2 - 0.5, 0.0, 1.0) * u_vig;
  fl = fl * v * u_flick;
  o = vec4(clamp(fl, 0.0, 1.0), c0.a);
}
