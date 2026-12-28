//#use blend
uniform float u_pr, u_t, u_k, u_mh; uniform vec3 u_c1, u_c2;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float nx = (xy.x - u_size.x * 0.5) / u_mh;
  float ny = (xy.y - u_size.y * 0.5) / u_mh;
  float v = (sin(nx * u_k + u_t) + sin(ny * u_k * 0.9 - u_t * 1.3)
           + sin((nx + ny) * u_k * 0.7 + u_t * 0.7) + sin(length(vec2(nx, ny)) * u_k * 1.3 - u_t)) / 8.0 + 0.5;
  float f = v * 0.5 + (xy.x / u_size.x) * 0.5;
  float th = u_pr * 1.2 - 0.1;
  float m = f > th ? 1.0 : 0.0;
  float e = clamp(1.0 - abs(f - th) / 0.06, 0.0, 1.0);
  vec4 base = vec4(c.rgb, c.a * m);
  vec3 col = mix(u_c1, u_c2, 0.5 + 0.5 * sin(v * 20.0 + u_t));
  o = blend_fx(base, col, e, 3, 1.0);
}
