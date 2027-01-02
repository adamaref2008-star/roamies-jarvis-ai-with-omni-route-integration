package dev.skyforge.ai.motion;

import dev.skyforge.net.PosePayload;
import dev.skyforge.client.ClientState;
import java.util.function.Function;
import net.minecraft.world.entity.player.Player;
import net.neoforged.fml.ModList;

/**
 * Fresh Animations moves the limbs through Entity Model Features, after every pose has been set. It is asked, by its own switch for this,
 * to hold still for a player while the suit is flying, landing or aiming, and only for that player. Walking about stays Fresh Animations' own.
 */
final class Fresh {
   private Fresh() {
   }

   static void start() {
      if (!ModList.get().isLoaded("entity_model_features")) {
         return;
      }
      try {
         Function<Object, Boolean> ours = e -> e instanceof Player p && busy(p);
         Class.forName("traben.entity_model_features.EMFAnimationApi").getMethod("registerPauseCondition", Function.class).invoke(null, ours);
         org.slf4j.LoggerFactory.getLogger("skyforge").info("Fresh Animations: will hold still while the suit flies");
      } catch (ReflectiveOperationException | LinkageError e) {
         org.slf4j.LoggerFactory.getLogger("skyforge").warn("Entity Model Features has changed, its player animations may show through in flight", e);
      }
   }

   private static boolean busy(Player p) {
      Motion m = Motion.of(p);
      PosePayload pose = ClientState.POSES.get(p.getId());
      return !m.flight.still(1) || !m.flight.still(0) || m.acting() || m.armed() || pose != null && pose.firing();
   }
}
