void main() {
  float e = texture(u_in, v_uv).r;
  o = vec4(vec3(smoothstep(0.08, 0.35, e)), 1.0);
}
