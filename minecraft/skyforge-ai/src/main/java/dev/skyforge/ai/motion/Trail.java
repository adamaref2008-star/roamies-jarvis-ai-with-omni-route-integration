package dev.skyforge.ai.motion;

import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.core.particles.DustParticleOptions;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;
import org.joml.Vector3f;

/** The coloured line a racing suit leaves behind it, laid along the path it really flew. */
final class Trail {
   private static final Map<Integer, Vec3> LAST = new HashMap<>();

   private Trail() {
   }

   static void tick() {
      Minecraft mc = Minecraft.getInstance();
      if (mc.level == null) {
         LAST.clear();
         return;
      }
      if (mc.isPaused()) {
         return;
      }
      for (Player p : mc.level.players()) {
         Vec3 now = p.position().add(0, 0.7, 0), was = LAST.put(p.getId(), now);
         Blueprint b = Forge.of(SuitHelper.active(p));
         double far = was == null ? 0 : was.distanceTo(now);
         if (b == null || !b.trail || p.onGround() || p.isInvisible() || far < 0.75 || far > 12) {
            continue;
         }
         DustParticleOptions line = new DustParticleOptions(new Vector3f((b.glow >> 16 & 255) / 255F, (b.glow >> 8 & 255) / 255F, (b.glow & 255) / 255F), 2.4F);
         Vec3 step = now.subtract(was), side = step.cross(new Vec3(0, 1, 0));
         side = side.lengthSqr() < 1.0E-4 ? new Vec3(0.35, 0, 0) : side.normalize().scale(0.35);
         if (b.flagship) {
            int turn = Math.min(9, (int)Math.ceil(far / 0.4));
            Vec3 across = side.normalize(), up = across.cross(step).normalize();
            int hot = b.flame >= 0 ? b.flame : b.glow;
            DustParticleOptions warm = new DustParticleOptions(new Vector3f((hot >> 16 & 255) / 255F, (hot >> 8 & 255) / 255F, (hot & 255) / 255F), 1.9F);
            for (int i = 0; i < turn; i++) {
               double t = i / (double)turn, a = (p.tickCount + t) * 0.9;
               Vec3 at = was.add(step.scale(t)).subtract(step.normalize().scale(1.4)), off = across.scale(Math.cos(a) * 0.5).add(up.scale(Math.sin(a) * 0.5));
               mc.level.addAlwaysVisibleParticle(warm, true, at.x + off.x, at.y + off.y, at.z + off.z, 0, 0, 0);
               mc.level.addAlwaysVisibleParticle(line, true, at.x - off.x, at.y - off.y, at.z - off.z, 0, 0, 0);
            }
            continue;
         }
         int count = Math.min(10, (int)Math.ceil(far / 0.35));
         for (int i = 0; i < count; i++) {
            Vec3 at = was.add(step.scale((double)i / count)).subtract(step.normalize().scale(1.2));
            for (int k = -1; k <= 1; k += 2) {
               mc.level.addAlwaysVisibleParticle(line, true, at.x + side.x * k, at.y, at.z + side.z * k, 0, 0, 0);
            }
         }
      }
   }
}
