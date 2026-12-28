//#use noise
//#use sampling
uniform sampler2D u_lum;
uniform float u_sp, u_s24, u_s70, u_s20, u_curve, u_rosette;
uniform vec2 u_dir;
uniform vec3 u_ink, u_paper;

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float L = texelFetch(u_lum, ivec2(xy), 0).r;
  float u = dot(xy, u_dir) + sin(xy.x / u_s24 + xy.y / u_s70) * u_sp * 1.3 * u_curve;
  float ph = fmodp(u / u_sp, 1.0);
  float tri = abs(ph - 0.5) * 2.0;
  float ink = clamp((0.5 * (1.0 - L) * 1.25 + 0.12 - tri * 0.5) * 6.0, 0.0, 1.0);
  vec2 r = xy - u_size * 0.5;
  float ros = 0.5 + 0.5 * sin(length(r) / (u_sp * 1.1) + atan(r.y, r.x) * 8.0);
  ink = clamp(ink + (ros > 0.97 ? 0.35 * u_rosette : 0.0), 0.0, 1.0);
  vec3 paper = u_paper * (0.96 + 0.04 * n_value2(xy, u_s20, u_s20, 5u, 0.0));
  vec3 out_rgb = clamp(mix(paper, u_ink, ink), 0.0, 1.0);
  float a = fetch(ivec2(xy)).a;
  o = vec4(out_rgb, a);
}
