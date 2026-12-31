package dev.skyforge.ai.gear;

import com.mojang.serialization.Codec;
import dev.skyforge.suit.SuitHelper;
import java.util.function.Supplier;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

/**
 * How somebody likes to fly and to land. The choice belongs to the player and goes with them from suit to suit; it is written on the chest
 * piece they are wearing, so everyone who can see them sees it. Only looks: nobody flies faster for it.
 */
public final class FlightStyle {
   public enum Fly {
      CLASSIC("Classic", "", "Hands by the hips, feet together."),
      ACE("Ace", "ace_", "One fist leads the way."),
      ARROW("Arrow", "arrow_", "Both arms out in front, thin as a needle."),
      DELTA("Delta", "delta_", "Arms swept back like the wings of a jet."),
      SPIRAL("Spiral", "", "Turns round and round at top speed."),
      DRIFTER("Drifter", "drifter_", "Leans back, hands behind the head."),
      TITAN("Titan", "titan_", "Upright and heavy, palms pushing down.");

      public final String label, clips, about;

      Fly(String label, String clips, String about) {
         this.label = label;
         this.clips = clips;
         this.about = about;
      }
   }

   public enum Land {
      AUTO("Automatic", "", 0, "Soft when you come down gently, three-point when you don't."),
      STEP("Soft step", "land_step", 18, "The knees give, and that's it."),
      FEATHER("Feather", "land_feather", 26, "Hangs on for a moment, toes first."),
      POINT("Three-point", "land_point", 34, "One knee, one fist, then up."),
      STOMP("Stomp", "land_stomp", 26, "Knee up, then straight through the floor."),
      SLIDE("Slide", "land_slide", 28, "Leans back and skids to a stop."),
      FLIP("Backflip", "land_flip", 30, "Once over backwards and onto both feet.");

      public final String label, clip, about;
      public final int ticks;

      Land(String label, String clip, int ticks, String about) {
         this.label = label;
         this.clip = clip;
         this.ticks = ticks;
         this.about = about;
      }
   }

   private static final String KEPT = "skyforge_flight_style";
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, "skyforge");
   private static final Supplier<DataComponentType<Integer>> STATE = PARTS.register("flight_style",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());

   private FlightStyle() {
   }

   static void register(IEventBus bus) {
      PARTS.register(bus);
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p && p.tickCount % 20 == 0) {
            write(p);
         }
      });
   }

   private static int state(LivingEntity e) {
      return SuitHelper.active(e) == null ? 0 : SuitHelper.socket(e).getOrDefault(STATE.get(), 0);
   }

   public static Fly fly(LivingEntity e) {
      return Fly.values()[Math.min(state(e) & 15, Fly.values().length - 1)];
   }

   public static Land land(LivingEntity e) {
      return Land.values()[Math.min(state(e) >> 4 & 15, Land.values().length - 1)];
   }

   /** "fly:2" or "land:3", from the menu. */
   public static String pick(ServerPlayer p, String what) {
      String[] q = what.split(":");
      int n = Integer.parseInt(q[1]);
      CompoundTag kept = kept(p);
      int now = kept.getInt(KEPT);
      if (q[0].equals("fly") && n >= 0 && n < Fly.values().length) {
         now = now & ~15 | n;
      } else if (q[0].equals("land") && n >= 0 && n < Land.values().length) {
         now = now & 15 | n << 4;
      } else {
         return "";
      }
      kept.putInt(KEPT, now);
      p.getPersistentData().put(Player.PERSISTED_NBT_TAG, kept);
      write(p);
      return "";
   }

   /** The part of a player's own notes that outlives them. */
   private static CompoundTag kept(ServerPlayer p) {
      return p.getPersistentData().getCompound(Player.PERSISTED_NBT_TAG);
   }

   private static void write(ServerPlayer p) {
      if (SuitHelper.active(p) != null) {
         ItemStack chest = SuitHelper.socket(p);
         int want = kept(p).getInt(KEPT);
         if (!chest.isEmpty() && chest.getOrDefault(STATE.get(), 0) != want) {
            chest.set(STATE.get(), want);
         }
      }
   }
}
