uniform float u_lo, u_hi;
void main() {
  float e = texture(u_in, v_uv).r;
  o = vec4(smoothstep(u_lo, u_hi, e), 0.0, 0.0, 1.0);
}
