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
 * How somebody likes to fly and to land, which wings they wear and how their back arms behave. The choice belongs to the player and goes with them from suit to suit; it is written on the chest
 * piece they are wearing, so everyone who can see them sees it. Flight, landing and wings are only looks: nobody flies faster for them.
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
      AUTO("Automatic", "", 0, "Soft step, or three-point if you hit hard."),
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

   public enum Wing {
      NONE("None", "Fly on the jets alone."),
      BLADE("Blade", "Steel feathers that fan out one by one."),
      JET("Jet", "Short, thick and fast, an engine in each."),
      LIGHT("Light", "Feathers of pure energy."),
      NANO("Nano", "Hundreds of plates that find their place.");

      public final String label, about;

      Wing(String label, String about) {
         this.label = label;
         this.about = about;
      }
   }

   /** What the back arms are for. */
   public enum Limb {
      AUTO("Automatic", "They look after themselves, and you."),
      FIGHT("Attack", "Reach further, hit faster, block nothing."),
      GUARD("Protect", "Closed in front of you: less gets through."),
      BUILD("Build", "Reach blocks from further off and dig faster.");

      public final String label, about;

      Limb(String label, String about) {
         this.label = label;
         this.about = about;
      }
   }

   /** Switches, each a bit that is set when the thing is OFF, so that everything starts out on. */
   public static final int GUARDIAN = 16, ATTACK = 17, BUILD = 18;
   private static final int[] COUNT = {4, 2, 6, 8};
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

   /** As seen on the suit they wear. */
   public static boolean on(LivingEntity e, int what) {
      return (state(e) >> what & 1) == 0;
   }

   /** As the server remembers it, suit or no suit. */
   public static boolean kept(ServerPlayer p, int what) {
      return (kept(p).getInt(KEPT) >> what & 1) == 0;
   }

   public static Fly fly(LivingEntity e) {
      return Fly.values()[Math.min(state(e) & 15, Fly.values().length - 1)];
   }

   public static Land land(LivingEntity e) {
      return Land.values()[Math.min(state(e) >> 4 & 15, Land.values().length - 1)];
   }

   public static Wing wing(LivingEntity e) {
      return Wing.values()[Math.min(state(e) >> 8 & 15, Wing.values().length - 1)];
   }

   /** Two, four, six or eight arms. */
   public static int arms(LivingEntity e) {
      return COUNT[state(e) >> 12 & 3];
   }

   public static Limb limb(LivingEntity e) {
      return Limb.values()[state(e) >> 14 & 3];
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
      } else if (q[0].equals("wing") && n >= 0 && n < Wing.values().length) {
         now = now & ~(15 << 8) | n << 8;
      } else if (q[0].equals("arms") && n >= 2 && n <= 8 && n % 2 == 0) {
         now = now & ~(3 << 12) | (n == 4 ? 0 : n == 2 ? 1 : n / 2 - 1) << 12;
      } else if (q[0].equals("limb") && n >= 0 && n < Limb.values().length) {
         now = now & ~(3 << 14) | n << 14;
      } else if (q[0].equals("gun") || q[0].equals("look") || q[0].equals("turn") || q[0].equals("cycle") || q[0].equals("part") || q[0].equals("shoulder")) {
         return dev.skyforge.ai.arms.Guns.pick(p, q[0], n);
      } else if (q[0].equals("guardian") || q[0].equals("attack") || q[0].equals("build")) {
         int bit = q[0].equals("guardian") ? GUARDIAN : q[0].equals("attack") ? ATTACK : BUILD;
         now = n == 1 ? now & ~(1 << bit) : now | 1 << bit;
      } else if (q[0].equals("reset")) {
         var d = dev.skyforge.power.PowerSystem.data(p);
         dev.skyforge.power.PowerSystem.setFlying(p, false);
         d.boosting = d.firing = d.iced = false;
         d.rollTicks = d.gear = 0;
         d.lastPose = null;                          // tell everyone again how it stands
         p.fallDistance = 0;
         p.setNoGravity(false);
         p.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.SLOW_FALLING, 100, 0, false, false));
         return "";
      } else if (q[0].equals("shape")) {
         return Stance.pick(p, n);
      } else if (q[0].equals("reach")) {
         return Stance.toggle(p);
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
