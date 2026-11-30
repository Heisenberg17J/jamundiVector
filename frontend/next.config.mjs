// NEXT_DIST_DIR permite compilar sin pisar la carpeta del servidor de desarrollo en marcha
export default { distDir: process.env.NEXT_DIST_DIR || '.next' };
